<div align="center">

# Quakewatch

**A Streamlit application for exploring, managing and analysing earthquake data.**

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/built%20with-Streamlit-ff4b4b.svg)](https://streamlit.io/)
[**Live App – Quakewatch**](https://yvnquakewatch.streamlit.app)

<img src="docs/screenshot-dashboard.png" alt="Quakewatch dashboard showing earthquake records and magnitude charts" width="800">

</div>

---

## About

Quakewatch allows users to explore earthquake records without manually analysing a dataset. It uses data from the [USGS Earthquake Catalog API](https://earthquake.usgs.gov/fdsnws/event/1/) and provides interactive charts, a world map, record management and an AI assistant for asking questions about the data.

The data retrieval script requests up to 500 earthquake events with a magnitude of 2.5 or higher. The selected data is cleaned, saved as a CSV file and imported into an SQLite database.

## Features

- **Secure login** – user registration, bcrypt password hashing, password requirements and a five-minute lockout after three consecutive incorrect password attempts.
- **Two-factor authentication (2FA)** – six-digit time-based one-time passwords through Google Authenticator.
- **Password recovery** – recovery using a configured security question and an authenticator code.
- **Data page** – browse, search and sort earthquake records.
- **Dashboard** – view record counts, average and maximum magnitudes, and grouped charts.
- **Record management** – create, read, update and delete records in SQLite.
- **Ask AI** – ask Groq questions about the earthquake data and listen to AI responses using text-to-speech.
- **Earthquake map** – explore earthquake locations, with markers and filters based on location and magnitude.
- **External data** – fetch GeoJSON records from USGS and import selected fields into the database.

## Tech Stack

| Area | Tools |
|---|---|
| Language | Python 3 |
| Web app | Streamlit |
| Database | SQLite |
| Security | bcrypt, PyOTP, regular expressions, Streamlit secrets |
| Data processing | pandas, requests |
| Visualisation | Plotly, Streamlit |
| AI | Groq (via the OpenAI Python client) |
| Text-to-speech | gTTS |
| Testing | pytest |

## Getting Started

**Prerequisites:** Python 3.11 or newer, Git and an internet connection for data retrieval, AI and text-to-speech.

```bash
git clone https://github.com/Yovnpc/CST1510_CW2.git
cd CST1510_CW2
python -m venv .venv
python -m pip install -r requirements.txt
python fetch_data.py
python load_data.py


The first command downloads and cleans the USGS data into `DATA/raw.csv`. The second imports it into the local SQLite database, `DATA/app.db`.

> If you already have your own edited records, back up the database before running `load_data.py` again, because re-importing the CSV replaces the existing earthquake records.

### 4. Configuration

The AI feature requires a Groq API key. Obtain your own key from the [Groq Console](https://console.groq.com/).

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` if the local secrets file does not already exist, then configure the key:

```toml
AI_API_KEY = "your-groq-api-key"
```

Alternatively, set `AI_API_KEY` as an environment variable.

**Never commit a real API key or the populated `.streamlit/secrets.toml` file to GitHub.** The rest of Quakewatch can be used without an AI key.

### Run Quakewatch

```bash
streamlit run main.py
```

Open the local address displayed by Streamlit in your browser.

## Usage

1. **Register** a new account using a password that meets the displayed password requirements.
2. **Log in** and follow the first-time OTP setup instructions. Add the setup key to Google Authenticator and enter its current six-digit code.
3. Set up a security question for password recovery.
4. Open the **Data** page to search and inspect earthquake records.
5. Use the **Dashboard** to view statistics and charts. Select a grouping column and numerical measure.
6. Use **Manage** to add, edit or delete individual earthquake records.
7. Open **Ask AI** to ask questions about the supplied data summary. Use the read-aloud option to hear an AI response.
8. Open the **Earthquake Map** to explore the geographical distribution of the records.
9. Use the **Log out** button when you have finished.

The AI assistant receives a summary and sample data rather than direct access to the complete database, so some questions may not be answerable from the information supplied.

<div align="center">
  <img src="docs/screenshot-login.png" alt="Quakewatch login and password recovery tabs" width="400">
  <img src="docs/screenshot-chat.png" alt="Quakewatch Ask AI page with Groq provider" width="400">
</div>

## Project Structure

```text
CST1510_CW2/
├── main.py                     # Login, registration, OTP and home
├── fetch_data.py               # Fetches and cleans USGS API data
├── load_data.py                # Imports the CSV into SQLite
├── app_model/
│   ├── __init__.py
│   ├── ai.py                   # AI client and data summary
│   ├── db.py                   # SQLite database connection
│   ├── records.py              # Record CRUD operations
│   ├── recovery.py             # Password recovery
│   ├── schema.py               # Database tables and migrations
│   ├── session.py              # Authentication and page protection
│   └── users.py                # Registration, login and OTP verification
├── pages/
│   ├── 1_Data.py               # Data viewer
│   ├── 2_Dashboard.py          # Statistics and charts
│   ├── 3_Manage.py             # Record management
│   ├── 4_Ask_AI.py             # AI assistant
│   └── 5_Earthquake_Map.py     # Interactive map
├── assets/                     # Application image assets
├── DATA/
│   ├── raw.csv                 # Earthquake dataset
│   └── app.db                  # Local database (generated; not committed)
├── .streamlit/
│   ├── config.toml             # Streamlit configuration
│   ├── secrets.toml.example    # Example secrets configuration
│   └── secrets.toml            # Local API key (not committed)
├── tests/
│   └── test_project.py         # Automated project tests
├── docs/
│   ├── screenshot-dashboard.png
│   ├── screenshot-login.png
│   └── screenshot-chat.png
├── requirements.txt
├── .gitignore
└── README.md
```

Local development folders, Python caches and practice files are omitted from this overview.

## Security

- Passwords are hashed and salted using bcrypt; plaintext passwords are not stored in SQLite.
- Regular expressions validate password strength during registration and password reset.
- Failed login attempts and lockout timestamps are stored in the database.
- PyOTP provides a second authentication step before access to protected pages.
- Password recovery uses a hashed security answer and an OTP.
- SQL values are passed using parameterised queries to reduce SQL injection risk.
- Protected pages check `st.session_state` and block unauthenticated access.
- The local database, API secrets and virtual environment are excluded through `.gitignore`.

This is a coursework application intended for demonstration and learning; further security and deployment testing would be needed before production use.

## Testing

From the project root, with the virtual environment activated, run:

```bash
python -m pytest -v tests/test_project.py
```

To run all tests in the project:

```bash
python -m pytest -v
```

Pytest reports the result of each discovered test. Review any failures before demonstrating the application.

## Deployment

Quakewatch is deployed on Streamlit Community Cloud.

[Access the live application here](https://yvnquakewatch.streamlit.app).

The SQLite database is automatically initialised with earthquake records from the CSV file when the records table does not exist. API keys are securely configured using Streamlit Cloud Secrets.
## Author

**Yovan Prakash Cahoolessur** · Student ID: M01154997 · [GitHub](https://github.com/Yovnpc)

BSc Artificial Intelligence and Data Science

Built for **CST1510**, Middlesex University.

## Acknowledgements

- **Data:** [USGS Earthquake Catalog API](https://earthquake.usgs.gov/fdsnws/event/1/)
- **Libraries:** [requests](https://requests.readthedocs.io/), [pandas](https://pandas.pydata.org/), [Streamlit](https://docs.streamlit.io/), [bcrypt](https://pypi.org/project/bcrypt/), [PyOTP](https://pyauth.github.io/pyotp/), [Plotly](https://plotly.com/python/), [gTTS](https://gtts.readthedocs.io/) and [pytest](https://docs.pytest.org/)
- **AI service:** [Groq](https://groq.com/), accessed using the OpenAI Python client.
- **Generative AI:** ChatGPT was used to assist with code explanations, debugging, password validation, account lockout, OTP, password recovery, AI-related troubleshooting and documentation.
