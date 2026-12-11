
import streamlit as st
import plotly.io as pio
# SalesIQ global Plotly chart theme
pio.templates["plotly_dark"].layout.update(
    paper_bgcolor="#0B0B0F",
    plot_bgcolor="#15151F",
    font=dict(
        family="Arial, sans-serif",
        color="#D4D4DC",
        size=12
    ),
    colorway=[
        "#E11D48",
        "#8B5CF6",
        "#10B981",
        "#F59E0B",
        "#38BDF8"
    ],
    xaxis=dict(
        gridcolor="#292938",
        zerolinecolor="#292938"
    ),
    yaxis=dict(
        gridcolor="#292938",
        zerolinecolor="#292938"
    )
)

pio.templates.default = "plotly_dark"

def apply_theme():
    st.markdown(
        """
        <style>
        /* Main application */
        .stApp {
            background: #0B0B0F;
            color: #E5E7EB;
        }

        [data-testid="stHeader"] {
            background: rgba(11, 11, 15, 0.95);
        }

        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1500px;
        }

        /* Sidebar */
        [data-testid="stSidebar"] {
            background: #111119;
            border-right: 1px solid #252734;
        }

        [data-testid="stSidebar"] * {
            color: #D4D4DC;
        }

        /* Headings */
        h1, h2, h3 {
            color: #F8FAFC !important;
            letter-spacing: -0.5px;
        }

        p, label, .stCaption {
            color: #A1A1AA;
        }

        /* Metric cards */
        [data-testid="stMetric"] {
            background: #15151F;
            border: 1px solid #292938;
            border-radius: 14px;
            padding: 18px;
        }

        [data-testid="stMetricLabel"] {
            color: #A1A1AA;
        }

        [data-testid="stMetricValue"] {
            color: #FFFFFF;
        }

        /* Tabs */
        [data-testid="stTabs"] button {
            color: #A1A1AA;
            font-weight: 600;
        }

        [data-testid="stTabs"] button[aria-selected="true"] {
            color: #FF416C;
            border-bottom-color: #E11D48;
        }

        /* Buttons */
        .stButton button,
        .stDownloadButton button {
            background: #E11D48;
            color: #FFFFFF;
            border: 1px solid #F43F5E;
            border-radius: 9px;
            font-weight: 600;
            transition: all 0.2s ease;
        }

        .stButton button:hover,
        .stDownloadButton button:hover {
            background: #BE123C;
            border-color: #FB7185;
            color: #FFFFFF;
        }

        /* Inputs */
        .stTextInput input,
        .stSelectbox div[data-baseweb="select"],
        .stMultiSelect div[data-baseweb="select"],
        .stDateInput input,
        .stTextArea textarea {
            background: #171720;
            color: #FFFFFF;
            border-color: #353545;
            border-radius: 9px;
        }

        /* Chat */
        [data-testid="stChatMessage"] {
            background: #15151F;
            border: 1px solid #292938;
            border-radius: 14px;
            padding: 14px;
            margin-bottom: 12px;
        }

        [data-testid="stChatInput"] {
            border-color: #454052;
            border-radius: 12px;
        }

        /* Data tables */
        [data-testid="stDataFrame"] {
            border: 1px solid #292938;
            border-radius: 12px;
            overflow: hidden;
        }

        /* Expanders */
        [data-testid="stExpander"] {
            background: #15151F;
            border: 1px solid #292938;
            border-radius: 10px;
        }

        /* File uploader */
        [data-testid="stFileUploader"] {
            background: #15151F;
            border: 1px dashed #454052;
            border-radius: 12px;
            padding: 12px;
        }

        /* Dividers */
        hr {
            border-color: #292938;
        }

        /* Success, warning and information messages */
        [data-testid="stAlert"] {
            border-radius: 10px;
        }
/* SalesIQ premium header */
.salesiq-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 28px 32px;
    margin-bottom: 28px;
    background: linear-gradient(120deg, #171722, #111119);
    border: 1px solid #292938;
    border-radius: 18px;
}

.salesiq-eyebrow {
    color: #FF416C;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
    margin-bottom: 8px;
}

.salesiq-header h1 {
    color: #FFFFFF !important;
    font-size: 38px;
    font-weight: 800;
    margin: 0;
    letter-spacing: -1.5px;
}

.salesiq-header h1 span {
    color: #FF416C;
}

.salesiq-header p {
    color: #A1A1AA;
    font-size: 14px;
    margin: 8px 0 0 0;
}

.salesiq-status {
    display: flex;
    align-items: center;
    gap: 9px;
    color: #A1A1AA;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
    background: #1B1B27;
    border: 1px solid #303044;
    border-radius: 30px;
    padding: 10px 15px;
}

.status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #10B981;
    box-shadow: 0 0 10px #10B981;
}

@media (max-width: 700px) {
    .salesiq-header {
        flex-direction: column;
        align-items: flex-start;
        gap: 20px;
        padding: 22px;
    }
}

/* Premium KPI cards */
[data-testid="stMetric"] {
    background: linear-gradient(145deg, #191923, #12121A);
    border: 1px solid #303040;
    border-radius: 16px;
    padding: 22px 20px;
    min-height: 125px;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.18);
    transition: all 0.25s ease;
}

[data-testid="stMetric"]:hover {
    border-color: #E11D48;
    transform: translateY(-3px);
    box-shadow: 0 10px 25px rgba(225, 29, 72, 0.10);
}

[data-testid="stMetricLabel"] {
    color: #A1A1AA !important;
    font-size: 13px !important;
    font-weight: 600 !important;
}

[data-testid="stMetricValue"] {
    color: #FFFFFF !important;
    font-size: 27px !important;
    font-weight: 750 !important;
}


/* Eclipse navigation - Streamlit tabs */
[data-testid="stTabs"] [data-baseweb="tab-list"] {
    gap: 8px;
    background: transparent;
    border-bottom: 1px solid #292938;
}

[data-testid="stTabs"] [data-baseweb="tab"] {
    background-color: #15151F;
    border: 1px solid #292938;
    border-radius: 10px 10px 0 0;
    padding: 12px 18px;
    color: #A1A1AA !important;
    font-weight: 600;
}

[data-testid="stTabs"] [data-baseweb="tab"][aria-selected="true"] {
    background-color: #25131C;
    color: #FF416C !important;
    border-bottom: 2px solid #E11D48;
}

[data-testid="stTabs"] [data-baseweb="tab"]:hover {
    background-color: #20202B;
    color: #FFFFFF !important;
}


/* Eclipse AI Analyst workspace */

.ai-workspace-header {
    background: linear-gradient(120deg, #1D1425, #15151F);
    border: 1px solid #393047;
    border-radius: 18px;
    padding: 25px 28px;
    margin-bottom: 22px;
}

.ai-workspace-label {
    color: #C084FC;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
}

.ai-workspace-header h2 {
    color: #FFFFFF !important;
    font-size: 27px;
    margin: 8px 0;
}

.ai-workspace-header p {
    color: #A1A1AA;
    font-size: 14px;
    margin-bottom: 0;
}

/* AI conversation messages */
[data-testid="stChatMessage"] {
    background: #171720;
    border: 1px solid #303040;
    border-radius: 14px;
    padding: 16px;
    margin-bottom: 14px;
}

/* AI question input */
[data-testid="stChatInput"] {
    background: #171720;
    border: 1px solid #454052;
    border-radius: 14px;
}

[data-testid="stChatInput"] textarea {
    color: #FFFFFF !important;
}

        </style>
        """,
        unsafe_allow_html=True,
    )
