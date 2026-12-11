
import os
import re
import json
import sqlite3
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI



# ============================================================
# 1. AI CLIENT
# ============================================================

def _get_config_value(name, default=""):
    """Read configuration from environment or Streamlit secrets."""

    value = os.getenv(name)

    if value:
        return value.strip()

    try:
        import streamlit as st
        value = st.secrets.get(name, default)
        return str(value).strip()
    except Exception:
        return default


def _get_client():
    env_path = Path(__file__).resolve().parent.parent / ".env"

    # Never override deployment environment variables.
    load_dotenv(dotenv_path=env_path, override=False)

    provider = _get_config_value(
        "AI_PROVIDER", "ollama"
    ).lower()

    if provider == "ollama":
        return OpenAI(
            api_key="ollama",
            base_url="http://localhost:11434/v1",
            timeout=120.0,
            max_retries=1
        )

    if provider == "cloud":
        api_key = _get_config_value("OPENAI_API_KEY")

        base_url = _get_config_value(
            "OPENAI_BASE_URL",
            "https://api.groq.com/openai/v1"
        )

        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY is missing. "
                "Check your cloud secrets or .env file."
            )

        return OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=60.0,
            max_retries=1
        )

    raise ValueError(
        "AI_PROVIDER must be 'ollama' or 'cloud'."
    )


# ============================================================
# 2. UNIVERSAL DATASET SCHEMA DESCRIPTION
# ============================================================

def _schema_description(df: pd.DataFrame) -> str:
    """Describe the actual uploaded dataset."""

    lines = [
        "DATASET OVERVIEW",
        f"Total records: {len(df)}",
        f"Total columns: {len(df.columns)}",
        "",
        "COLUMN DETAILS"
    ]

    for col in df.columns:
        series = df[col]

        dtype = str(series.dtype)
        missing_count = int(series.isna().sum())
        unique_count = int(series.nunique(dropna=True))

        sample_values = (
            series.dropna()
            .astype(str)
            .head(5)
            .tolist()
        )

        examples = ", ".join(
            repr(value[:70]) for value in sample_values
        )

        
        # Identify identifier columns before checking numeric types.
        column_name = str(col).strip().lower()

        identifier_tokens = {
            "id", "identifier", "uuid",
            "guid", "key", "code"
        }

        name_tokens = set(
            re.sub(r"[^a-z0-9]+", " ", column_name).split()
        )

        is_identifier = (
            bool(name_tokens.intersection(identifier_tokens))
            or column_name.endswith(("_number", "_no"))
        )

        if is_identifier:
            column_role = "Identifier"

        elif pd.api.types.is_datetime64_any_dtype(series):
            column_role = "Date/time"

        elif pd.api.types.is_numeric_dtype(series):
            column_role = "Numeric measure"

        elif unique_count <= 30:
            column_role = "Categorical dimension"

        else:
            column_role = "Descriptive text"


        safe_column = str(col).replace('"', "'")

        lines.append(
            f"""
Column: "{safe_column}"
Data type: {dtype}
Possible role: {column_role}
Unique values: {unique_count}
Missing values: {missing_count}
Sample values: {examples or "none"}
""".strip()
        )

    # Use actual newline characters.
    return "\n".join(lines)


# ============================================================
# 3. SEMANTIC COLUMN MATCHING
# ============================================================

# These groups recognise common alternative names for the
# same or closely related dataset concepts.
#
# This is a conservative matching aid, not a complete
# dictionary of every possible business term.

CONCEPT_ALIASES = {
    "product": {
        "product", "item", "sku", "merchandise",
        "goods", "stock_item"
    },

    "revenue": {
        "revenue", "sales_amount", "total_sales",
        "total_amount", "totalamount",
        "transaction_amount", "gross_revenue"
    },

    "sales": {
        "sales", "sale", "sales_amount",
        "total_sales", "revenue",
        "total_amount", "totalamount",
        "transaction_amount", "gross_revenue"
    },

    "project": {
        "project", "initiative", "program",
        "project_code", "project_id"
    },

    "region": {
        "region", "territory", "area",
        "geography", "location", "zone"
    },

    "customer": {
        "customer", "client", "buyer",
        "purchaser", "account"
    },

    "employee": {
        "employee", "staff", "worker",
        "personnel", "team_member"
    },

    "order": {
    "order", "orders", "transaction", "transactions",
    "purchase", "purchases", "invoice", "invoices",
    "booking", "bookings", "unique_orders",
    "distinct_orders", "order_count", "order_id"
},

    "quantity": {
        "quantity", "qty", "units",
        "unit_count", "volume"
    },

    "price": {
        "price", "unit_price", "selling_price",
        "cost", "amount_per_unit"
    },

    "profit": {
        "profit", "earnings", "net_income",
        "operating_income"
    },

    "department": {
        "department", "division", "business_unit",
        "team", "function"
    },

    "date": {
        "date", "day", "timestamp",
        "datetime", "time"
    },

    "country": {
        "country", "nation", "country_name"
    },

    "category": {
        "category", "classification",
        "type", "group", "segment"
    },

    "supplier": {
        "supplier", "vendor", "provider"
    },

    "student": {
        "student", "learner", "pupil"
    },

    "course": {
        "course", "class", "subject",
        "training_program"
    }
}


def _normalise_words(value: str) -> set[str]:
    """Convert a name into comparable words."""

    value = str(value).lower()

    value = re.sub(r"([a-z])([A-Z])", r"\1 \2", value)

    value = re.sub(r"[^a-z0-9]+", " ", value)

    ignored = {
        "the", "a", "an", "of", "for", "by",
        "and", "in", "on", "to", "with",
        "highest", "lowest", "total", "average",
        "maximum", "minimum", "top", "best",
        "overall", "number", "count"
    }

    return {
        word for word in value.split()
        if word and word not in ignored
    }



def _column_supports_concept(
    concept: str,
    column: str
) -> bool:

    concept = str(concept).strip().lower()
    column = str(column).strip().lower()

    concept_words = _normalise_words(concept)
    column_words = _normalise_words(column)

    if not concept_words or not column_words:
        return False

    # A year, month, quarter or day can be derived
    # from a genuine date/time column.
    temporal_concepts = {
        "year", "month", "quarter", "day"
    }

    date_indicators = {
        "date", "datetime", "timestamp",
        "time", "created", "updated"
    }

    if concept in temporal_concepts:
        if concept_words.intersection(column_words):
            return True

        if date_indicators.intersection(column_words):
            return True

    # Direct word match.
    if concept_words.intersection(column_words):
        return True

    # Recognised alternative names.
    for word in concept_words:
        aliases = CONCEPT_ALIASES.get(word, {word})

        for alias in aliases:
            alias_words = _normalise_words(alias)

            if alias_words.intersection(column_words):
                return True

    return False

    


def _extract_json_object(text: str) -> dict:
    """Extract a JSON object from the model response."""

    text = (text or "").strip()

    match = re.search(
        r"\{.*\}",
        text,
        flags=re.S
    )

    if not match:
        raise ValueError(
            "The AI could not provide a valid semantic assessment."
        )

    try:
        data = json.loads(match.group(0))

    except json.JSONDecodeError as exc:
        raise ValueError(
            "The AI returned an invalid semantic assessment."
        ) from exc

    if not isinstance(data, dict):
        raise ValueError(
            "The semantic assessment has an unexpected format."
        )

    return data


def _semantic_precheck(
    client,
    model: str,
    df: pd.DataFrame,
    question: str,
    schema: str,
    conversation: list
) -> dict:
    """
    Ask the model to map requested concepts to actual columns.

    Python then independently checks:
    - Whether each proposed column exists.
    - Whether its name supports the requested concept.
    - Whether the model marked the concept as supported.
    """

    # Deterministic mapping for Average Order Value (AOV).
    # AOV = total revenue / number of unique orders.
    if re.search(
        r"\b(average\s+order\s+value|aov|average\s+value\s+per\s+order)\b",
        question,
        flags=re.I
    ):
        revenue_column = next(
            (
                str(col)
                for col in df.columns
                if _column_supports_concept("revenue", str(col))
            ),
            None
        )

        order_id_column = next(
            (
                str(col)
                for col in df.columns
                if str(col).strip().lower() in {
                    "order_id",
                    "orderid",
                    "transaction_id",
                    "invoice_id"
                }
            ),
            None
        )

        if revenue_column is None or order_id_column is None:
            raise ValueError(
                "Average order value requires a recognised "
                "revenue column and order identifier."
            )

        return {
            "supported": True,
            "mappings": [
                {
                    "concept": "revenue",
                    "column": revenue_column
                },
                {
                    "concept": "unique_orders",
                    "column": order_id_column
                }
            ]
        }

    # Deterministic mapping for unique order counts.
    # An order count must use an actual order identifier.
    if re.search(
        r"\b(unique|distinct)\s+orders?\b|\borders?\s+count\b",
        question,
        flags=re.I
    ):
        order_id_column = next(
            (
                str(col)
                for col in df.columns
                if str(col).strip().lower() in {
                    "order_id",
                    "orderid",
                    "transaction_id",
                    "invoice_id"
                }
            ),
            None
        )

        if order_id_column is None:
            raise ValueError(
                "The dataset does not contain a recognised "
                "order identifier for counting unique orders."
            )

        return {
            "supported": True,
            "mappings": [
                {
                    "concept": "unique_orders",
                    "column": order_id_column
                }
            ]
        }

    available_columns = [str(col) for col in df.columns]

    semantic_prompt = f"""
You are a careful universal dataset semantic analyst.

Your task is to identify which actual dataset columns
represent the concepts requested by the user.

Do not generate SQL.

IMPORTANT RULES:

1. Identify the important business concepts in the question.
2. Identify both grouping concepts and requested measures.
3. Map each concept to an exact existing dataset column.
4. Never invent a column name.
5. Never substitute an unrelated business concept.
6. A product is NOT a project.
7. A customer is NOT an employee.
8. A department is NOT automatically a location.
9. A numeric column is NOT automatically revenue.
10. Recognise genuine alternative names when their meaning
    is supported by the column name and sample values.
11. If a concept is absent, mark it unsupported.
12. Use conversation context only to understand follow-up
    questions, not to invent missing dataset information.

13. IMPORTANT DATE HANDLING:
- Year is a derived concept that can be extracted from a date column.
- Month is a derived concept that can be extracted from a date column.
- Quarter is a derived concept that can be extracted from a date column.
- If the user asks about year and the dataset has order_date,
  map year to the exact column order_date.
- If the user asks about month and the dataset has a date column,
  map month to that date column.
- Do not mark year, month or quarter unsupported merely because
  there is no separate year, month or quarter column.
- The SQL generation stage will perform the date extraction.


EXAMPLES:

Question: Which year has the highest revenue?

If the dataset contains order_date and sales_amount:
year -> order_date
revenue -> sales_amount

Question: Which product has the highest revenue?

If the dataset contains product_name and sales_amount:
product -> product_name
revenue -> sales_amount

Question: Which project has the highest revenue?

If the dataset contains product_name and sales_amount,
but no project-related column:
project -> unsupported

Question: Which region has the highest sales?

If the dataset contains region and sales_amount:
region -> region
sales -> sales_amount

AVAILABLE COLUMNS:
{json.dumps(available_columns)}

DATASET SCHEMA:
{schema}

IMPORTANT:
Identify concepts ONLY from the CURRENT USER QUESTION.
Do not carry over subjects from previous questions.
Use conversation history only when the current question
clearly contains a follow-up reference such as "that one"
or "what about the previous result".

RECENT CONVERSATION:
{json.dumps(conversation[-8:], ensure_ascii=False)}

CURRENT USER QUESTION:
{question}

RETURN ONLY VALID JSON IN THIS EXACT STRUCTURE:

{{
  "supported": true,
  "mappings": [
    {{
      "concept": "product",
      "column": "product_name",
      "supported": true
    }},
    {{
      "concept": "revenue",
      "column": "sales_amount",
      "supported": true
    }}
  ],
  "missing_concepts": []
}}

If a concept is missing, use:

{{
  "supported": false,
  "mappings": [
    {{
      "concept": "project",
      "column": null,
      "supported": false
    }}
  ],
  "missing_concepts": ["project"]
}}

Do not include markdown or explanations.
"""

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a strict semantic column mapper. "
                    "Never map unrelated business concepts."
                )
            },
            {
                "role": "user",
                "content": semantic_prompt
            }
        ],
        temperature=0,
        max_tokens=500
    )

    raw_response = (
        response.choices[0].message.content or ""
    )

    assessment = _extract_json_object(raw_response)

    mappings = assessment.get("mappings", [])
        # --------------------------------------------------
    # DETERMINISTIC CATEGORY MAPPING
    # --------------------------------------------------

    explicit_category_patterns = {
        "customer": r"\bcustomers?\b",
        "product": r"\bproducts?\b",
        "region": r"\bregions?\b",
        "employee": r"\bemployees?\b",
        "department": r"\bdepartments?\b",
        "supplier": r"\bsuppliers?\b",
        "country": r"\bcountries?\b",
        "category": r"\bcategories\b"
    }

    category_concepts = set(
        explicit_category_patterns.keys()
    )

    explicit_concepts = [
        concept
        for concept, pattern in explicit_category_patterns.items()
        if re.search(pattern, question, flags=re.I)
    ]

    # Remove category mappings that the current question
    # does not explicitly request.
    mappings = [
        mapping
        for mapping in mappings
        if not isinstance(mapping, dict)
        or str(mapping.get("concept", "")).strip().lower()
        not in category_concepts
        or str(mapping.get("concept", "")).strip().lower()
        in explicit_concepts
    ]

    # Find the actual dataset column for each explicitly
    # requested category.
    for concept in explicit_concepts:

        matching_column = next(
    (
        str(col)
        for col in df.columns
        if (
            _column_supports_concept(
                concept,
                str(col)
            )
            and not re.search(
                r"(^|[_\s])(id|identifier|uuid|guid|key|code)([_\s]|$)",
                str(col),
                flags=re.I
            )
        )
    ),
    None
)

        if matching_column:

            mappings = [
                mapping
                for mapping in mappings
                if not (
                    isinstance(mapping, dict)
                    and str(
                        mapping.get("concept", "")
                    ).strip().lower() == concept
                )
            ]

            mappings.append({
                "concept": concept,
                "column": matching_column,
                "supported": True
            })

    if not isinstance(mappings, list) or not mappings:
        raise ValueError(
            "The AI could not identify the dataset columns "
            "needed for this question. Please rephrase it."
        )

    verified_mappings = []
    missing_concepts = []

    actual_columns = {
        str(col).lower(): str(col)
        for col in df.columns
    }

    for mapping in mappings:

        if not isinstance(mapping, dict):
            continue

        concept = str(
            mapping.get("concept", "")
        ).strip()

        proposed_column = mapping.get("column")

        model_supported = mapping.get("supported") is True

        if not concept:
            continue

        if not model_supported or not proposed_column:
            missing_concepts.append(concept)
            continue

        proposed_column = str(proposed_column).strip()

        # The model must use an actual dataset column.
        real_column = actual_columns.get(
            proposed_column.lower()
        )

        if real_column is None:
            missing_concepts.append(concept)
            continue

        # Independently check whether the column name supports
        # the requested business concept.
        if not _column_supports_concept(
            concept,
            real_column
        ):
            missing_concepts.append(concept)
            continue

        verified_mappings.append({
            "concept": concept,
            "column": real_column
        })

    # Remove duplicate missing concepts.
    missing_concepts = list(dict.fromkeys(missing_concepts))

    if (
        assessment.get("supported") is not True
        or missing_concepts
        or not verified_mappings
    ):
        missing_text = ", ".join(
            missing_concepts
        ) or "the requested information"

        raise ValueError(
            "The uploaded dataset does not contain sufficient "
            f"verified information about: {missing_text}. "
            "Please ask about concepts represented in the dataset."
        )

    return {
        "supported": True,
        "mappings": verified_mappings
    }


# ============================================================
# 4. SAFE SQL EXTRACTION
# ============================================================

def _extract_sql(text: str) -> str:

    text = (text or "").strip()

    match = re.search(
        r"```(?:sql)?\s*(.*?)```",
        text,
        flags=re.I | re.S
    )

    if match:
        text = match.group(1).strip()

    cleaned = text.strip()

    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].rstrip()

    if not re.match(
        r"^(SELECT|WITH)\b",
        cleaned,
        flags=re.I
    ):
        raise ValueError(
            "The AI did not return a read-only SELECT query. "
            "Please rephrase your question."
        )

    if ";" in cleaned:
        raise ValueError(
            "Only one SQL statement is allowed."
        )

    forbidden = re.search(
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|"
        r"ATTACH|DETACH|PRAGMA|VACUUM|REINDEX|TRIGGER|"
        r"INDEX|GRANT|REVOKE|INTO|LOAD_EXTENSION)\b",
        cleaned,
        flags=re.I
    )

    if forbidden:
        raise ValueError(
            "The generated query contains a blocked SQL operation."
        )

    return cleaned

def _enforce_normalized_grouping(
    sql: str,
    category_columns: list = None
) -> str:
    """
    Normalize verified category columns in SELECT
    and group by the normalized SELECT expression.
    """

    if not category_columns:
        return sql

    for column in category_columns:

        column = str(column).strip()

        if not column:
            continue

        escaped = re.escape(column)

        identifier = (
            rf'(?:{escaped}|"{escaped}"|'
            rf'`{escaped}`|\[{escaped}\])'
        )

        select_pattern = re.compile(
            rf'(\bSELECT\s+)'
            rf'{identifier}'
            rf'(?:\s+AS\s+([A-Za-z_]\w*))?'
            rf'(\s*,)',
            flags=re.I
        )

        match = select_pattern.search(sql)

        if not match:
            continue

        alias = match.group(2) or column

        normalized_expression = (
            f"COALESCE(NULLIF(LOWER(TRIM({column})), ''), "
            f"'Unknown') AS {alias}"
        )

        sql = select_pattern.sub(
            lambda m: (
                m.group(1)
                + normalized_expression
                + m.group(3)
            ),
            sql,
            count=1
        )

        # Replace GROUP BY category or GROUP BY alias
        # with GROUP BY 1.
        group_pattern = re.compile(
            rf'(\bGROUP\s+BY\s+)'
            rf'(?:{identifier}|{re.escape(alias)})'
            rf'(?=\s*(?:,|ORDER\s+BY\b|LIMIT\b|$))',
            flags=re.I
        )

        sql = group_pattern.sub(
            r'\g<1>1',
            sql,
            count=1
        )

    return sql


# ============================================================
# 5. SQL SCHEMA VALIDATION
# ============================================================

def _validate_sql_schema(
    df: pd.DataFrame,
    sql: str
) -> None:
    """Validate SQL against the actual dataset."""

    connection = sqlite3.connect(":memory:")

    try:
        df.to_sql(
            "sales",
            connection,
            index=False,
            if_exists="replace"
        )

        connection.execute(
            "PRAGMA query_only = ON"
        )

        connection.execute(
            f"EXPLAIN QUERY PLAN {sql}"
        ).fetchall()

    except sqlite3.Error as exc:
        raise ValueError(
            f"SQL schema validation failed: {exc}"
        ) from exc

    finally:
        connection.close()


# ============================================================
# 6. READ-ONLY SQL EXECUTION
# ============================================================

def _run_read_only_sql(
    df: pd.DataFrame,
    sql: str
) -> pd.DataFrame:

    connection = sqlite3.connect(":memory:")

    try:
        df.to_sql(
            "sales",
            connection,
            index=False,
            if_exists="replace"
        )

        connection.execute(
            "PRAGMA query_only = ON"
        )

        allowed = {
            sqlite3.SQLITE_SELECT,
            sqlite3.SQLITE_READ,
            sqlite3.SQLITE_FUNCTION,
            getattr(sqlite3, "SQLITE_RECURSIVE", -1)
        }

        def authorizer(
            action,
            arg1,
            arg2,
            database,
            trigger
        ):
            if action in allowed:
                return sqlite3.SQLITE_OK

            return sqlite3.SQLITE_DENY

        connection.set_authorizer(authorizer)

        # Stop queries that consume excessive processing time.
        connection.set_progress_handler(
            lambda: 1,
            20000000
        )

        result = pd.read_sql_query(
            sql,
            connection
        )

        return result.head(500)

    finally:
        connection.close()


# ============================================================
# 7. MAIN UNIVERSAL AI ANALYST
# ============================================================

def ask_sales_question(
    df: pd.DataFrame,
    question: str,
    history: list[dict[str, str]] | None = None
):

    if df is None or df.empty:
        raise ValueError(
            "There are no valid records to analyse."
        )

    if not question or not question.strip():
        raise ValueError(
            "Please enter a question."
        )

    # --------------------------------------------------------
    # INITIALISE AI
    # --------------------------------------------------------

    client = _get_client()

    
    provider = _get_config_value(
        "AI_PROVIDER", "ollama"
    ).lower()

    model = (
        "qwen2.5:3b"
        if provider == "ollama"
        else (
            _get_config_value(
                "AI_MODEL", "openai/gpt-oss-120b"
            ) or "openai/gpt-oss-120b"
        )
    )


    schema = _schema_description(df)

    conversation = (history or [])[-8:]

    # --------------------------------------------------------
    # STEP 1: VERIFY REQUESTED CONCEPTS
    # --------------------------------------------------------

    semantic_result = _semantic_precheck(
        client=client,
        model=model,
        df=df,
        question=question,
        schema=schema,
        conversation=conversation
    )

    semantic_mappings = semantic_result["mappings"]

    category_columns = [
        mapping["column"]
        for mapping in semantic_mappings
        if mapping["concept"].strip().lower() in {
            "region",
            "product",
            "category",
            "country",
            "department",
            "customer",
            "employee",
            "supplier"
        }
    ]

    

    # --------------------------------------------------------
    # STEP 2: GENERATE SQL
    # --------------------------------------------------------

    sql_prompt = f"""
You are a universal AI data analyst.

Analyse the uploaded structured dataset.

RULES:

- Generate exactly ONE SQLite SELECT query.
- Never use a SELECT alias in GROUP BY when it has the same name as an original source column.
- When SELECT contains a normalized category expression, use GROUP BY 1 to group by that exact first SELECT expression. Never use the original category column name.
- When normalizing a category in SELECT, repeat the complete normalization expression in GROUP BY. Never group by the original column.
- The only available table is sales.
- Use exact column names from the dataset schema.
- Never invent column names.
- Never substitute unrelated business concepts.
- Preserve the user's original question.
- Use the verified semantic mappings below.
- Use appropriate aggregations.
- When the user asks for average order value, AOV, or average value per order, calculate total revenue divided by the number of distinct orders.
- Use SUM(revenue_column) * 1.0 / COUNT(DISTINCT order_id_column).
- Use the verified semantic mapping for revenue as the revenue column and unique_orders as the order identifier.
- Never use AVG(revenue_column) for average order value.
- Never use GROUP BY order_id_column for average order value.
- Average order value must return exactly one result row for the entire dataset unless the user explicitly requests a breakdown by another dimension.
- When grouping by a text category, ignore differences in capitalization and leading or trailing spaces.
- When grouping a text category, always use this exact SQL expression:
  COALESCE(NULLIF(LOWER(TRIM(column_name)), ''), 'Unknown')
- Use the same normalized expression in both SELECT and GROUP BY.
- Never return NULL, None, NaN, or empty strings as category labels.
- Display all missing or empty category values as 'Unknown'.
- Return one result row per normalized category.
- Preserve the correct aggregation and descending or ascending sort order requested by the user.
- Do not discard records with missing category values unless explicitly requested.
- Use appropriate date functions when needed.
- Whenever the user asks for revenue by year, highest revenue year, or lowest revenue year, extract the year from the actual date column using strftime('%Y', order_date).
- YEAR is not a dataset column. Never use YEAR, year, or TRIM(YEAR) as a source column.
- Never apply text category normalization to date expressions or extracted years.
- For yearly revenue calculations, use strftime('%Y', order_date) AS year and GROUP BY 1.
- Use SUM(sales_amount) for total revenue by year, including highest and lowest year questions.
- Never use CAST(date_column AS DATE) to extract a year in SQLite.
- When grouping by year, use GROUP BY 1.
- Return years as four-digit strings without thousands separators.
- When the user asks for revenue by month, use strftime('%Y-%m', date_column) to group by calendar month and year.
- When the user asks to show, display, or provide a monthly revenue trend, sort the results chronologically by the year-month expression in ascending order.
- Do not sort a monthly trend by revenue unless the user explicitly asks for highest or lowest months or requests ranking by revenue.
- Give year-month expressions the alias month, not year.
- When asked for the highest or lowest month, sort by the requested aggregation and use LIMIT 1.
- Do not use nested SELECT queries when a single aggregation query can answer the question.
- For highest or lowest category questions, aggregate once, sort by the aggregate, and use LIMIT 1.
- When the user asks to show, list, display, or compare a metric by a category, return ALL category groups.
- Do not use LIMIT 1 for a category breakdown unless the user explicitly asks for the highest or lowest category.
- A request for "revenue by region" means revenue for every region, not only the highest-revenue region.
- Do not carry over LIMIT 1 or highest/lowest ranking instructions from a previous question when the current question requests a complete category breakdown.
- Always prioritize the current user's explicit question over the previous question's intent.
- When the user asks for the highest or lowest month by total revenue, always use SUM(revenue_column), never MIN() or MAX() on individual transaction values.
- For lowest total revenue, calculate SUM() for every month, then sort the monthly totals using ORDER BY total_revenue ASC LIMIT 1.
- For highest total revenue, calculate SUM() for every month, then sort the monthly totals using ORDER BY total_revenue DESC LIMIT 1.
- MIN() and MAX() must only be used when the user explicitly asks for the minimum or maximum individual value.
- Do not re-aggregate an already aggregated result.
- Keep results reasonably small.
- Use LIMIT 100 unless the user requests otherwise.
- Use conversation context for follow-up questions.
- Never generate write operations.
- Never generate multiple SQL statements.
- Never add WHERE filters unless explicitly requested by the user.
- Never assume a data quality, status, date, or category filter.
- When grouping text categories, normalize capitalization and whitespace.
- Include missing category values as Unknown unless explicitly excluded.
- Do not filter out records without explicit user instructions.

VERIFIED SEMANTIC MAPPINGS:
{json.dumps(semantic_mappings, indent=2)}

DATASET SCHEMA:
{schema}

RECENT CONVERSATION:
{conversation}

USER QUESTION:
{question}

Return ONLY one SQLite SQL query.
"""

    sql_response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Generate safe, read-only SQLite SQL only. "
                    "Use the supplied verified column mappings."
                )
            },
            {
                "role": "user",
                "content": sql_prompt
            }
        ],
        temperature=0,
        max_tokens=1200
    )

    raw_sql = (
        sql_response.choices[0].message.content or ""
    ).strip()

    sql = _extract_sql(raw_sql)


    sql = _enforce_normalized_grouping(
        sql,
        category_columns=category_columns
    )


    # --------------------------------------------------------
    # STEP 3: VALIDATE SQL AND ATTEMPT ONE CORRECTION
    # --------------------------------------------------------

    max_attempts = 2

    for attempt in range(max_attempts):

        try:
            _validate_sql_schema(df, sql)
            break

        except (ValueError, sqlite3.Error) as exc:

            if attempt == max_attempts - 1:
                raise ValueError(
                    "I couldn't generate a valid query using "
                    "the available dataset columns. "
                    f"Details: {exc}"
                ) from exc

            repair_prompt = f"""
You are an expert SQLite query correction assistant.

Correct the invalid SQL using the actual dataset schema.

RULES:

- Use only existing column names.
- Never invent columns.
- Never substitute unrelated business concepts.
- Generate SQLite-compatible SQL only.
- Never use PostgreSQL, MySQL, or other database-specific functions.
- Never use TO_CHAR for date formatting.
- Use SQLite strftime('%Y-%m', date_column) for year-month extraction.
- Use SQLite strftime('%Y', date_column) for year extraction.
- Use only functions supported by SQLite.
- Preserve the original question.
- Preserve the verified semantic mappings.
- Return exactly one read-only SELECT query.
- The only table is sales.
- Do not include explanations or markdown.

USER QUESTION:
{question}

VERIFIED SEMANTIC MAPPINGS:
{json.dumps(semantic_mappings, indent=2)}

DATASET SCHEMA:
{schema}

INVALID SQL:
{sql}

VALIDATION ERROR:
{str(exc)}

Return only corrected SQL.
"""

            repair_response = client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Correct SQLite SQL using the supplied "
                            "dataset schema and verified mappings."
                        )
                    },
                    {
                        "role": "user",
                        "content": repair_prompt
                    }
                ],
                temperature=0,
                max_tokens=1200
            )

            raw_sql = (
                repair_response.choices[0].message.content or ""
            ).strip()

            sql = _extract_sql(raw_sql)
            sql = _enforce_normalized_grouping(
    sql,
    category_columns=category_columns
)

    # --------------------------------------------------------
    # STEP 4: EXECUTE USING READ-ONLY SQL SAFEGUARDS
    # --------------------------------------------------------

    result = _run_read_only_sql(
        df,
        sql
    )

    # --------------------------------------------------------
    # STEP 5: GENERATE NATURAL LANGUAGE ANSWER
    # --------------------------------------------------------

    # Format numeric values before sending results to the AI
    formatted_result = result.head(100).copy()

    for column in formatted_result.select_dtypes(include="number").columns:
        if formatted_result[column].dtype.kind in "iu":
            formatted_result[column] = formatted_result[column].map(
                lambda value: f"{value:,.0f}"
            )
        else:
            formatted_result[column] = formatted_result[column].map(
                lambda value: f"{value:,.2f}"
            )

    answer_prompt = f"""
You are a precise universal AI data analyst.

Answer the user's question using the SQL result.


RULES:

- Use only the SQL result below as the source of facts.
- Never invent, estimate, modify, or assume any values.
- Never add categories, rows, columns, or records that are not in the SQL result.
- Preserve the exact row order returned by SQL.
- When listing multiple rows, include every row exactly once.
- Copy numeric values exactly as displayed in the SQL result.
- Never independently recalculate totals or rankings.
- Do not claim a category is missing if it appears in the result.
- Do not omit any rows when summarising a multi-row result.
- Do not reorder results, even when you think another order is better.
- If the result is empty, explain that no matching records were found.
- Do not assume the dataset is about sales.
- Preserve the original meaning of the question.
- If the result does not support an answer, clearly explain the limitation.
- Use concise, clear language.


USER QUESTION:
{question}

SQL:
{sql}

RESULT:
{formatted_result.to_string(index=False)}

Provide a clear and concise answer.
"""

    answer_response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise universal AI data analyst. "
                    "Never invent results."
                )
            },
            {
                "role": "user",
                "content": answer_prompt
            }
        ],
        temperature=0.2,
        max_tokens=700
    )

    answer = (
        answer_response.choices[0].message.content
        or "The query ran, but no written summary was returned."
    )

    # --------------------------------------------------------
    # STEP 6: RETURN RESULTS
    # --------------------------------------------------------

    return {
        "answer": answer,
        "sql": sql,
        "data": result,
        "model": model
    }
