from pathlib import Path
import io
import json
import pandas as pd
import plotly.express as px
import streamlit as st
import os

from modules.data_generator import generate_sales_data
from modules.data_loader import load_uploaded_file
from modules.data_cleaner import clean_sales_data
from modules.data_profiler import profile_data
from modules.analytics import find_column, summarize, grouped_sales, monthly_sales, detect_columns
from modules.ai_analyst import ask_sales_question

st.set_page_config(page_title="SalesIQ | Sales Intelligence", page_icon="📊", layout="wide")

from modules.ui import apply_theme

apply_theme()

st.markdown("""
<div class="salesiq-header">
    <div>
        <div class="salesiq-eyebrow">INTELLIGENCE PLATFORM</div>
        <h1>SalesIQ <span>✦</span></h1>
        <p>Understand your sales. Discover opportunities. Make smarter decisions.</p>
    </div>
    <div class="salesiq-status">
        <span class="status-dot"></span>
        ANALYTICS ACTIVE
    </div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("Data source")
    source = st.radio("Choose your data source", ["Use sample dataset", "Upload your own file"])
    st.divider()
    st.markdown("**Supported formats**")
    st.caption("CSV, XLSX, XLS")
    st.divider()
    ai_provider = os.getenv("AI_PROVIDER", "ollama").strip().lower()

if ai_provider == "cloud":
    st.caption("AI Analyst powered by Groq cloud AI.")
else:
    st.caption("AI Analyst powered by local Ollama.")

@st.cache_data
def get_sample_data():
    return generate_sales_data(5000)

raw_df = None
if source == "Use sample dataset":
    raw_df = get_sample_data()
    st.sidebar.success("5,000+ synthetic sales records loaded")
else:
    uploaded = st.sidebar.file_uploader("Upload sales data", type=["csv", "xlsx", "xls"])
    if uploaded:
        try:
            raw_df = load_uploaded_file(uploaded)
        except Exception as exc:
            st.error(f"Could not read the uploaded file: {exc}")

if raw_df is None:
    st.info("Choose the sample dataset or upload a CSV/Excel file to begin.")
    st.stop()

clean_df, cleaning_report = clean_sales_data(raw_df)
raw_profile = profile_data(raw_df)
clean_profile = profile_data(clean_df)
valid_df = clean_df[clean_df["data_quality_status"] == "Valid"].copy()

tabs = st.tabs([
    "Sales dashboard", "Data quality overview", "Raw data",
    "Cleaned data", "Cleaning report", "🤖 AI Sales Analyst"
])

with tabs[0]:
    st.subheader("Sales performance")
    st.caption("Analytics use valid records only. Missing descriptive values are grouped as 'Unknown'.")

    detected = detect_columns(valid_df)
    st.markdown("**Automatically detected business columns**")
    st.json(detected)

    filtered = valid_df.copy()
    date_col = find_column(filtered, "date")
    product_col = find_column(filtered, "product")
    country_col = find_column(filtered, "country")
    revenue_col = find_column(filtered, "revenue")

    f1, f2, f3 = st.columns(3)
    if date_col:
        dates = pd.to_datetime(filtered[date_col], errors="coerce")
        valid_dates = dates.dropna()
        if not valid_dates.empty:
            min_date, max_date = valid_dates.min().date(), valid_dates.max().date()
            chosen = f1.date_input("Order date range", value=(min_date, max_date),
                                   min_value=min_date, max_value=max_date)
            if isinstance(chosen, tuple) and len(chosen) == 2:
                start, end = pd.Timestamp(chosen[0]), pd.Timestamp(chosen[1]) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
                filtered = filtered[(pd.to_datetime(filtered[date_col], errors="coerce") >= start) &
                                    (pd.to_datetime(filtered[date_col], errors="coerce") <= end)]
    if product_col:
        products = sorted(filtered[product_col].dropna().astype(str).unique().tolist())
        selected_products = f2.multiselect("Product / category", products, default=products)
        if selected_products:
            filtered = filtered[filtered[product_col].astype(str).isin(selected_products)]
        elif products:
            filtered = filtered.iloc[0:0]
    if country_col:
        countries = sorted(filtered[country_col].dropna().astype(str).unique().tolist())
        selected_countries = f3.multiselect("Country / region", countries, default=countries)
        if selected_countries:
            filtered = filtered[filtered[country_col].astype(str).isin(selected_countries)]
        elif countries:
            filtered = filtered.iloc[0:0]

    stats = summarize(filtered)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total revenue", f"{stats['total_revenue']:,.2f}" if stats["total_revenue"] is not None else "Not available")
    k2.metric("Total orders", f"{stats['total_orders']:,}" if stats["total_orders"] is not None else "Order ID unavailable")
    k3.metric("Average order value", f"{stats['average_order_value']:,.2f}" if stats["average_order_value"] is not None else "Not available")
    k4.metric("Units sold", f"{stats['total_units']:,.0f}" if stats["total_units"] is not None else "Quantity unavailable")

    if filtered.empty:
        st.warning("No valid records match the selected filters.")
    elif not revenue_col:
        st.warning("A revenue column was not recognized. Check whether your file contains Sales, Revenue, or Sales Amount.")
    else:
        chart_left, chart_right = st.columns(2)
        with chart_left:
            st.markdown("**Monthly revenue trend**")
            if date_col:
                trend = monthly_sales(filtered, date_col, revenue_col)
                if not trend.empty:
                    fig = px.line(trend, x="Month", y="Revenue", markers=True, title="Revenue by month")
                    st.plotly_chart(fig, width="stretch")
                else:
                    st.info("No usable order dates are available for a monthly trend.")
            else:
                st.info("A date column was not recognized; monthly trend is unavailable.")
        with chart_right:
            st.markdown("**Revenue by product / category**")
            if product_col:
                grouped = grouped_sales(filtered, product_col, revenue_col, limit=12)
                fig = px.bar(grouped, x=revenue_col, y=product_col, orientation="h", title="Top product groups by revenue")
                fig.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(fig, width="stretch")
            else:
                st.info("No product or category column was recognized.")

        lower_left, lower_right = st.columns(2)
        with lower_left:
            st.markdown("**Top 10 products / categories**")
            if product_col:
                top = grouped_sales(filtered, product_col, revenue_col, limit=10)
                top.columns = ["Product / category", "Revenue"]
                st.dataframe(top, width="stretch", hide_index=True)
            else:
                st.info("No product or category column was recognized.")
        with lower_right:
            st.markdown("**Revenue by country / region**")
            if country_col:
                geo = grouped_sales(filtered, country_col, revenue_col, limit=15)
                geo.columns = ["Country / region", "Revenue"]
                st.dataframe(geo, width="stretch", hide_index=True)
            else:
                st.info("No country or region column was recognized.")

        st.markdown("**Filtered sales data**")
        st.dataframe(filtered.head(500), width="stretch", hide_index=True)
        csv = filtered.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download filtered analytics data", csv,
                           file_name="salesiq_filtered_sales.csv", mime="text/csv")

with tabs[1]:
    st.subheader("Data quality overview")
    left, right = st.columns(2)
    with left:
        st.markdown("**Missing values by column (before cleaning)**")
        missing = raw_df.isna().sum().sort_values(ascending=False)
        missing = missing[missing > 0]
        if not missing.empty:
            fig = px.bar(x=missing.index, y=missing.values, labels={"x": "Column", "y": "Missing cells"})
            st.plotly_chart(fig, width="stretch")
        else:
            st.success("No missing values detected in the raw dataset.")
    with right:
        st.markdown("**Record status after cleaning**")
        status = clean_df["data_quality_status"].value_counts().rename_axis("Status").reset_index(name="Records")
        fig = px.pie(status, names="Status", values="Records", hole=.45)
        st.plotly_chart(fig, width="stretch")
    st.markdown("**Dataset profile**")
    st.dataframe(pd.DataFrame({
        "Metric": ["Rows", "Columns", "Missing cells", "Duplicate rows"],
        "Before cleaning": [raw_profile["rows"], raw_profile["columns"], raw_profile["missing_cells"], raw_profile["duplicate_rows"]],
        "After cleaning": [clean_profile["rows"], clean_profile["columns"], clean_profile["missing_cells"], clean_profile["duplicate_rows"]],
    }), width="stretch", hide_index=True)

with tabs[2]:
    st.subheader("Raw dataset preview")
    st.warning("Original data, before cleaning.")
    st.dataframe(raw_df.head(100), width="stretch")
    st.caption(f"Showing first 100 of {len(raw_df):,} rows.")

with tabs[3]:
    st.subheader("Cleaned dataset preview")
    st.success("Cleaning rules applied. Rows marked 'Needs review' should be checked before business reporting.")
    status_filter = st.multiselect("Filter by quality status",
                                   options=clean_df["data_quality_status"].unique().tolist(),
                                   default=clean_df["data_quality_status"].unique().tolist())
    view = clean_df[clean_df["data_quality_status"].isin(status_filter)]
    st.dataframe(view.head(200), width="stretch")
    st.caption(f"Showing up to 200 of {len(view):,} matching rows.")
    st.download_button("⬇️ Download cleaned CSV", clean_df.to_csv(index=False).encode("utf-8"),
                       file_name="salesiq_cleaned_data.csv", mime="text/csv")
    xlsx_buffer = io.BytesIO()
    with pd.ExcelWriter(xlsx_buffer, engine="openpyxl") as writer:
        clean_df.to_excel(writer, index=False, sheet_name="Cleaned Sales")
    st.download_button("⬇️ Download cleaned Excel", xlsx_buffer.getvalue(),
                       file_name="salesiq_cleaned_data.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with tabs[4]:
    st.subheader("Cleaning audit report")
    st.write({
        "Original rows": cleaning_report["original_rows"],
        "Cleaned rows": cleaning_report["cleaned_rows"],
        "Duplicates removed": cleaning_report["duplicate_rows_removed"],
        "Valid rows": cleaning_report["rows_valid"],
        "Rows needing review": cleaning_report["rows_needing_review"],
    })
    for step in cleaning_report["cleaning_steps"]:
        st.markdown(f"- {step}")
    st.markdown("**Missing values remaining after cleaning**")
    remaining = clean_df.isna().sum()
    remaining = remaining[remaining > 0]
    if remaining.empty:
        st.success("No missing cells remain.")
    else:
        st.dataframe(remaining.rename("Missing cells").to_frame(), width="stretch")
    report_json = json.dumps(cleaning_report, indent=2).encode("utf-8")
    st.download_button("⬇️ Download cleaning report (JSON)", report_json,
                       file_name="salesiq_cleaning_report.json", mime="application/json")

with tabs[5]:
    st.markdown("""
    <div class="ai-workspace-header">
        <div class="ai-workspace-label">SALESIQ INTELLIGENCE ENGINE</div>
        <h2>✦ AI Sales Analyst</h2>
        <p>Ask questions in plain English. Explore your sales data and uncover business insights.</p>
    </div>
    """, unsafe_allow_html=True)

    st.caption("Answers use valid, cleaned records from the currently selected data source.")
    if ai_provider == "ollama":
        st.info("Ollama must be running on this Mac while using the AI Analyst.")

    
    if "salesiq_chat" not in st.session_state:
        st.session_state.salesiq_chat = []

    if "salesiq_last_result" not in st.session_state:
        st.session_state.salesiq_last_result = None

    # Migrate the previous latest result into chat history.
    # This preserves the most recent result from the old layout.
    old_result = st.session_state.salesiq_last_result

    if old_result is not None:
        for message in reversed(st.session_state.salesiq_chat):
            if message["role"] == "assistant" and "result" not in message:
                message["result"] = old_result
                break

        st.session_state.salesiq_last_result = None

    # Display conversation history.
    for i, message in enumerate(st.session_state.salesiq_chat):

        if message["role"] == "user":
            left, right = st.columns([3, 2])

            with right:
                with st.chat_message("user"):
                    st.markdown(message["content"])

        else:
            with st.chat_message("assistant"):
                st.markdown(message["content"])

                if message.get("model"):
                    st.caption(f"Model: {message['model']}")

                # Display this assistant message's query result.
                result = message.get("result")

                if result is not None:
                    data = result.get("data")

                    if isinstance(data, pd.DataFrame) and not data.empty:
                        st.markdown("**Query result**")
                        st.dataframe(data, width="stretch", hide_index=True)

                        numeric_cols = data.select_dtypes(
                            include="number"
                        ).columns.tolist()

                        text_cols = data.select_dtypes(
                            exclude="number"
                        ).columns.tolist()

                        if numeric_cols and text_cols and len(data) <= 100:
                            chart_col = st.selectbox(
                                "Chart category",
                                text_cols,
                                key=f"ai_chart_category_{i}"
                            )

                            value_col = st.selectbox(
                                "Chart value",
                                numeric_cols,
                                key=f"ai_chart_value_{i}"
                            )

                            chart_df = data.nlargest(20, value_col)

                            fig = px.bar(
                                chart_df,
                                x=chart_col,
                                y=value_col,
                                title=f"{value_col} by {chart_col}"
                            )

                            st.plotly_chart(fig, width="stretch")

                    elif isinstance(data, pd.DataFrame):
                        st.info("The query returned no rows.")

                    if result.get("sql"):
                        with st.expander("View generated SQL"):
                            st.code(result["sql"], language="sql")

    # Clear conversation button.
    if st.session_state.salesiq_chat:
        if st.button("Clear AI conversation"):
            st.session_state.salesiq_chat = []
            st.session_state.salesiq_last_result = None
            st.rerun()

    # Chat input stays at the bottom, after the conversation.
    question = st.chat_input(
        "Example: Which product line generated the highest revenue?"
    )

    if question:
        st.session_state.salesiq_chat.append({
            "role": "user",
            "content": question
        })

        # Keep recent conversation context for the AI.
        history = st.session_state.salesiq_chat[-8:-1]

        try:
            with st.spinner("Analysing your sales data..."):
                result = ask_sales_question(
                    valid_df,
                    question,
                    history=[
                        {
                            "role": m["role"],
                            "content": m["content"]
                        }
                        for m in history
                    ],
                )

            st.session_state.salesiq_chat.append({
                "role": "assistant",
                "content": result["answer"],
                "model": result["model"],
                "result": result
            })

        except Exception as exc:
            error_text = (
                f"I couldn't complete that analysis: {exc}"
            )

            st.session_state.salesiq_chat.append({
                "role": "assistant",
                "content": error_text
            })

        # Refresh to display the new messages in the correct order.
        st.rerun()


st.divider()
st.caption("SalesIQ Phase 3 • AI answers are based on the currently loaded valid sales records.")
