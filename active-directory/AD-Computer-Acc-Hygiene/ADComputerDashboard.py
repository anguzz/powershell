import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st


# -----------------------
# Configuration
# -----------------------
CSV_PATH = "AD_Computer_Account_Inventory.csv"

DATE_COLS = [
    "CreatedDate",
    "ModifiedDate",
    "LastLogonDate",
    "PasswordLastSet",
]

NUMERIC_COLS = [
    "DaysInactive",
    "LogonCount",
    "UserAccountControl",
    "SPNCount",
    "SupportedEncryptionTypes",
]

BOOLEAN_COLS = [
    "Enabled",
    "Inactive60Days",
    "NoRecordedLastLogon",
    "NoOperatingSystem",
    "NoPasswordLastSet",
    "PasswordNotRequired",
    "WorkstationTrustAccount",
    "ExactUAC4128",
    "PotentialPreCreatedCandidate",
    "ProtectedFromAccidentalDeletion",
]

STATUS_OPTIONS = [
    "Active under 45 days",
    "Inactive 45-59 days",
    "Inactive 60-89 days",
    "Inactive 90-179 days",
    "Inactive 180-364 days",
    "Inactive 365+ days",
    "No recorded logon",
]


# -----------------------
# Helper functions
# -----------------------
def to_bool(series: pd.Series) -> pd.Series:
    """Convert CSV text values into real Boolean values."""
    values = series.fillna("").astype(str).str.strip().str.lower()

    return values.isin([
        "true",
        "1",
        "yes",
        "y",
        "t",
    ])


def safe_string_column(
    dataframe: pd.DataFrame,
    column: str,
) -> pd.Series:
    """Return a safe string column even if the column is missing."""
    if column not in dataframe.columns:
        return pd.Series(
            [""] * len(dataframe),
            index=dataframe.index,
        )

    return dataframe[column].fillna("").astype(str)


def download_csv(dataframe: pd.DataFrame) -> bytes:
    """Convert a dataframe into downloadable UTF-8 CSV content."""
    return dataframe.to_csv(index=False).encode("utf-8")


@st.cache_data
def load_data(path: str) -> pd.DataFrame:
    """Load and normalize the AD computer inventory CSV."""
    dataframe = pd.read_csv(
        path,
        dtype=str,
        encoding="utf-8-sig",
    )

    dataframe.replace(
        {
            "": np.nan,
            "None": np.nan,
            "none": np.nan,
            "NULL": np.nan,
            "null": np.nan,
        },
        inplace=True,
    )

    # Normalize dates
    for column in DATE_COLS:
        if column in dataframe.columns:
            dataframe[column] = pd.to_datetime(
                dataframe[column],
                errors="coerce",
            )

    # Normalize numbers
    for column in NUMERIC_COLS:
        if column in dataframe.columns:
            dataframe[column] = pd.to_numeric(
                dataframe[column],
                errors="coerce",
            )

    # Normalize Boolean fields
    for column in BOOLEAN_COLS:
        if column in dataframe.columns:
            dataframe[column] = to_bool(dataframe[column])
        else:
            dataframe[column] = False

    # Ensure central fields exist
    if "Name" not in dataframe.columns:
        dataframe["Name"] = ""

    if "Enabled" not in dataframe.columns:
        dataframe["Enabled"] = False

    if "DaysInactive" not in dataframe.columns:
        dataframe["DaysInactive"] = np.nan

    if "LastLogonDate" not in dataframe.columns:
        dataframe["LastLogonDate"] = pd.NaT

    if "OperatingSystem" not in dataframe.columns:
        dataframe["OperatingSystem"] = np.nan

    if "OrganizationalPath" not in dataframe.columns:
        dataframe["OrganizationalPath"] = np.nan

    # Recalculate helper fields
    dataframe["NoRecordedLastLogon"] = dataframe[
        "LastLogonDate"
    ].isna()

    dataframe["NoOperatingSystem"] = (
        safe_string_column(
            dataframe,
            "OperatingSystem",
        )
        .str.strip()
        .eq("")
    )

    if "PasswordLastSet" in dataframe.columns:
        dataframe["NoPasswordLastSet"] = dataframe[
            "PasswordLastSet"
        ].isna()

    # Inactivity status
    conditions = [
        dataframe["NoRecordedLastLogon"],
        dataframe["DaysInactive"].ge(365),
        dataframe["DaysInactive"].ge(180),
        dataframe["DaysInactive"].ge(90),
        dataframe["DaysInactive"].ge(60),
        dataframe["DaysInactive"].ge(45),
    ]

    choices = [
        "No recorded logon",
        "Inactive 365+ days",
        "Inactive 180-364 days",
        "Inactive 90-179 days",
        "Inactive 60-89 days",
        "Inactive 45-59 days",
    ]

    dataframe["ActivityStatus"] = np.select(
        conditions,
        choices,
        default="Active under 45 days",
    )

    # Candidate classification
    candidate_conditions = [
        dataframe["PotentialPreCreatedCandidate"],
        (
            dataframe["ExactUAC4128"]
            & dataframe["NoRecordedLastLogon"]
        ),
        (
            dataframe["ExactUAC4128"]
            & dataframe["DaysInactive"].ge(60)
        ),
        dataframe["ExactUAC4128"],
        dataframe["DaysInactive"].ge(365),
        dataframe["DaysInactive"].ge(60),
    ]

    candidate_choices = [
        "A: Strong pre-created candidate",
        "B: UAC 4128, no logon",
        "C: UAC 4128, inactive 60+ days",
        "D: UAC 4128 review",
        "E: Inactive 365+ days",
        "F: Inactive 60+ days",
    ]

    dataframe["ReviewBucket"] = np.select(
        candidate_conditions,
        candidate_choices,
        default="G: Lower priority",
    )

    # Candidate score for sorting, not an automatic removal decision
    score = pd.Series(
        0,
        index=dataframe.index,
        dtype="int64",
    )

    score += np.where(
        dataframe["ExactUAC4128"],
        30,
        0,
    )

    score += np.where(
        dataframe["PasswordNotRequired"],
        20,
        0,
    )

    score += np.where(
        dataframe["NoRecordedLastLogon"],
        25,
        0,
    )

    score += np.where(
        dataframe["NoPasswordLastSet"],
        15,
        0,
    )

    score += np.where(
        dataframe["NoOperatingSystem"],
        10,
        0,
    )

    score += np.where(
        dataframe["DaysInactive"].ge(365),
        20,
        np.where(
            dataframe["DaysInactive"].ge(180),
            15,
            np.where(
                dataframe["DaysInactive"].ge(60),
                10,
                0,
            ),
        ),
    )

    dataframe["ReviewScore"] = score

    return dataframe


# -----------------------
# Application
# -----------------------
st.set_page_config(
    page_title="AD Computer Account Dashboard",
    layout="wide",
)

st.title("AD Computer Account Dashboard")

st.caption(
    "Use this dashboard for discovery and validation. "
    "A high review score does not mean an account is automatically safe to remove."
)

try:
    df = load_data(CSV_PATH)
except FileNotFoundError:
    st.error(
        f"Could not find {CSV_PATH}. Place the CSV in the same folder "
        "as this Streamlit script, or update CSV_PATH."
    )
    st.stop()
except Exception as error:
    st.error(f"Unable to load the CSV: {error}")
    st.stop()


# -----------------------
# Sidebar filters
# -----------------------
st.sidebar.header("Filters")

df_view = df.copy()

# Account state
enabled_options = st.sidebar.multiselect(
    "Account state",
    [True, False],
    default=[True, False],
    format_func=lambda value: "Enabled" if value else "Disabled",
)

if enabled_options:
    df_view = df_view[
        df_view["Enabled"].isin(enabled_options)
    ]


# Activity status
status_present = [
    status
    for status in STATUS_OPTIONS
    if status in df_view["ActivityStatus"].unique()
]

# Default: inactive 45+ days plus no recorded logon
default_statuses = [
    status
    for status in [
        "Inactive 45-59 days",
        "Inactive 60-89 days",
        "Inactive 90-179 days",
        "Inactive 180-364 days",
        "Inactive 365+ days",
        "No recorded logon",
    ]
    if status in status_present
]

selected_statuses = st.sidebar.multiselect(
    "Activity status",
    status_present,
    default=default_statuses,
)

if selected_statuses:
    df_view = df_view[
        df_view["ActivityStatus"].isin(selected_statuses)
    ]


# Review bucket
review_options = sorted(
    df_view["ReviewBucket"]
    .dropna()
    .unique()
    .tolist()
)

selected_review_buckets = st.sidebar.multiselect(
    "Review bucket",
    review_options,
    default=review_options,
)

if selected_review_buckets:
    df_view = df_view[
        df_view["ReviewBucket"].isin(
            selected_review_buckets
        )
    ]


# Exact UAC 4128
uac_4128_filter = st.sidebar.multiselect(
    "Exact UAC 4128",
    [True, False],
    default=[True, False],
    format_func=lambda value: "Yes" if value else "No",
)

if uac_4128_filter:
    df_view = df_view[
        df_view["ExactUAC4128"].isin(
            uac_4128_filter
        )
    ]


# Potential pre-created candidate
candidate_filter = st.sidebar.multiselect(
    "Potential pre-created candidate",
    [True, False],
    default=[True, False],
    format_func=lambda value: "Yes" if value else "No",
)

if candidate_filter:
    df_view = df_view[
        df_view[
            "PotentialPreCreatedCandidate"
        ].isin(candidate_filter)
    ]


# Operating system
if "OperatingSystem" in df_view.columns:
    os_values = sorted(
        safe_string_column(
            df_view,
            "OperatingSystem",
        )
        .replace("", "Not populated")
        .unique()
        .tolist()
    )

    # Default: Windows client operating systems only
    # This intentionally excludes anything containing "Server".
    default_os = [
        os_name
        for os_name in os_values
        if (
            "windows" in os_name.lower()
            and "server" not in os_name.lower()
        )
    ]

    selected_os = st.sidebar.multiselect(
        "Operating system",
        os_values,
        default=default_os,
    )

    if selected_os:
        os_filter_series = safe_string_column(
            df_view,
            "OperatingSystem",
        ).replace("", "Not populated")

        df_view = df_view[
            os_filter_series.isin(selected_os)
        ]


# Review score
minimum_score = st.sidebar.number_input(
    "Minimum review score",
    min_value=0,
    max_value=120,
    value=0,
    step=5,
)

df_view = df_view[
    df_view["ReviewScore"] >= minimum_score
]


# Search
search_text = st.sidebar.text_input(
    "Search name, DNS name, OU, description, GUID, or DN"
)

if search_text:
    term = search_text.strip().lower()

    search_columns = [
        column
        for column in [
            "Name",
            "SamAccountName",
            "DNSHostName",
            "Description",
            "OrganizationalPath",
            "DistinguishedName",
            "ObjectGUID",
        ]
        if column in df_view.columns
    ]

    search_mask = pd.Series(
        False,
        index=df_view.index,
    )

    for column in search_columns:
        search_mask = (
            search_mask
            | safe_string_column(
                df_view,
                column,
            )
            .str.lower()
            .str.contains(
                term,
                na=False,
                regex=False,
            )
        )

    df_view = df_view[search_mask]


# -----------------------
# KPIs
# -----------------------
kpi1, kpi2, kpi3, kpi4, kpi5, kpi6 = st.columns(6)

kpi1.metric(
    "Computer accounts",
    f"{len(df_view):,}",
)

kpi2.metric(
    "Enabled",
    f"{int(df_view['Enabled'].sum()):,}",
)

inactive_60_count = int(
    (
        df_view["DaysInactive"].ge(60)
        | df_view["NoRecordedLastLogon"]
    ).sum()
)

kpi3.metric(
    "Inactive 60+ / no logon",
    f"{inactive_60_count:,}",
)

kpi4.metric(
    "Exact UAC 4128",
    f"{int(df_view['ExactUAC4128'].sum()):,}",
)

kpi5.metric(
    "Pre-created candidates",
    f"{int(df_view['PotentialPreCreatedCandidate'].sum()):,}",
)

kpi6.metric(
    "No recorded logon",
    f"{int(df_view['NoRecordedLastLogon'].sum()):,}",
)

st.divider()


# -----------------------
# Charts row 1
# -----------------------
left_chart, right_chart = st.columns(2)

activity_counts = (
    df_view["ActivityStatus"]
    .value_counts()
    .reindex(
        STATUS_OPTIONS,
        fill_value=0,
    )
    .reset_index()
)

activity_counts.columns = [
    "ActivityStatus",
    "Count",
]

activity_chart = px.bar(
    activity_counts,
    x="ActivityStatus",
    y="Count",
    title="Computer accounts by activity status",
    color="ActivityStatus",
)

activity_chart.update_layout(
    showlegend=False,
    xaxis_title="",
)

left_chart.plotly_chart(
    activity_chart,
    use_container_width=True,
)

review_counts = (
    df_view["ReviewBucket"]
    .value_counts()
    .sort_index()
    .reset_index()
)

review_counts.columns = [
    "ReviewBucket",
    "Count",
]

review_chart = px.bar(
    review_counts,
    x="ReviewBucket",
    y="Count",
    title="Computer accounts by review bucket",
    color="ReviewBucket",
)

review_chart.update_layout(
    showlegend=False,
    xaxis_title="",
)

right_chart.plotly_chart(
    review_chart,
    use_container_width=True,
)

st.divider()


# -----------------------
# Charts row 2
# -----------------------
left_chart_2, right_chart_2 = st.columns(2)

os_series = safe_string_column(
    df_view,
    "OperatingSystem",
).replace("", "Not populated")

os_counts = (
    os_series
    .value_counts()
    .head(15)
    .reset_index()
)

os_counts.columns = [
    "OperatingSystem",
    "Count",
]

os_chart = px.bar(
    os_counts,
    x="Count",
    y="OperatingSystem",
    orientation="h",
    title="Top operating systems",
)

os_chart.update_layout(
    yaxis={
        "categoryorder": "total ascending",
    }
)

left_chart_2.plotly_chart(
    os_chart,
    use_container_width=True,
)

inactivity_chart_data = df_view[
    df_view["DaysInactive"].notna()
].copy()

if not inactivity_chart_data.empty:
    inactivity_chart = px.histogram(
        inactivity_chart_data,
        x="DaysInactive",
        nbins=50,
        color="ExactUAC4128",
        title="Recorded inactivity distribution",
        labels={
            "ExactUAC4128": "Exact UAC 4128",
        },
    )

    right_chart_2.plotly_chart(
        inactivity_chart,
        use_container_width=True,
    )
else:
    right_chart_2.info(
        "No populated DaysInactive values are available "
        "for the current filter selection."
    )

st.divider()


# -----------------------
# Charts row 3
# -----------------------
left_chart_3, right_chart_3 = st.columns(2)

scatter_data = df_view[
    df_view["DaysInactive"].notna()
].copy()

hover_columns = [
    column
    for column in [
        "Name",
        "Enabled",
        "OperatingSystem",
        "LastLogonDate",
        "PasswordLastSet",
        "UserAccountControl",
        "ExactUAC4128",
        "PotentialPreCreatedCandidate",
        "ReviewBucket",
        "OrganizationalPath",
    ]
    if column in scatter_data.columns
]

if not scatter_data.empty:
    scatter_chart = px.scatter(
        scatter_data,
        x="DaysInactive",
        y="ReviewScore",
        color="ReviewBucket",
        hover_name="Name",
        hover_data=hover_columns,
        title="Inactivity versus review score",
    )

    left_chart_3.plotly_chart(
        scatter_chart,
        use_container_width=True,
    )
else:
    left_chart_3.info(
        "No inactivity values are available for the scatter chart."
    )

ou_series = safe_string_column(
    df_view,
    "OrganizationalPath",
).replace("", "Not populated")

ou_counts = (
    ou_series
    .value_counts()
    .head(15)
    .reset_index()
)

ou_counts.columns = [
    "OrganizationalPath",
    "Count",
]

ou_chart = px.bar(
    ou_counts,
    x="Count",
    y="OrganizationalPath",
    orientation="h",
    title="Top AD paths by computer count",
)

ou_chart.update_layout(
    yaxis={
        "categoryorder": "total ascending",
    }
)

right_chart_3.plotly_chart(
    ou_chart,
    use_container_width=True,
)

st.divider()


# -----------------------
# Focused discovery sections
# -----------------------
st.subheader("Pre-created account review")

candidate_data = df_view[
    df_view["ExactUAC4128"]
    | df_view["PotentialPreCreatedCandidate"]
].copy()

candidate_columns = [
    column
    for column in [
        "Name",
        "Enabled",
        "CreatedDate",
        "LastLogonDate",
        "DaysInactive",
        "PasswordLastSet",
        "LogonCount",
        "OperatingSystem",
        "UserAccountControl",
        "PasswordNotRequired",
        "ExactUAC4128",
        "PotentialPreCreatedCandidate",
        "ReviewScore",
        "ReviewBucket",
        "Description",
        "OrganizationalPath",
        "DistinguishedName",
    ]
    if column in candidate_data.columns
]

candidate_table = candidate_data[
    candidate_columns
].sort_values(
    by=[
        "ReviewScore",
        "CreatedDate",
    ],
    ascending=[
        False,
        True,
    ],
)

st.dataframe(
    candidate_table,
    height=400,
    use_container_width=True,
)

st.download_button(
    "Download pre-created account review CSV",
    data=download_csv(candidate_table),
    file_name="AD-Computer-PreCreated-Review.csv",
    mime="text/csv",
)

st.divider()


# -----------------------
# Full drill-down table
# -----------------------
st.subheader("Computer account drill-down")

table_columns = [
    column
    for column in [
        "Name",
        "SamAccountName",
        "Enabled",
        "DNSHostName",
        "IPv4Address",
        "OperatingSystem",
        "OperatingSystemVersion",
        "CreatedDate",
        "ModifiedDate",
        "LastLogonDate",
        "PasswordLastSet",
        "DaysInactive",
        "ActivityStatus",
        "LogonCount",
        "UserAccountControl",
        "PasswordNotRequired",
        "WorkstationTrustAccount",
        "ExactUAC4128",
        "PotentialPreCreatedCandidate",
        "ReviewScore",
        "ReviewBucket",
        "Description",
        "Location",
        "ManagedBy",
        "ProtectedFromAccidentalDeletion",
        "SPNCount",
        "OrganizationalPath",
        "DistinguishedName",
        "ObjectGUID",
        "SID",
    ]
    if column in df_view.columns
]

df_table = df_view[table_columns].copy()

sort_columns = [
    column
    for column in [
        "ReviewScore",
        "DaysInactive",
        "CreatedDate",
    ]
    if column in df_table.columns
]

if sort_columns:
    df_table = df_table.sort_values(
        by=sort_columns,
        ascending=[
            False
            for _ in sort_columns
        ],
        na_position="last",
    )

st.dataframe(
    df_table,
    height=600,
    use_container_width=True,
)

st.download_button(
    "Download filtered computer account CSV",
    data=download_csv(df_table),
    file_name="AD-Computer-Accounts-Filtered.csv",
    mime="text/csv",
)