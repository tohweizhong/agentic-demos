# Google Cloud Technologies Summit '26 — Technical Conference Website

Welcome to the **Google Cloud Technologies Summit '26** informational website! This is a state-of-the-art, responsive, single-day technical conference informational web application built using **Python and Flask** on the server side, and a modern **Vanilla HTML5, CSS3, and ES6 JavaScript** frontend.

---

## 🚀 Key Features

1. **Elegant Timetable & Schedule Layout**: Renders a vertical timeline starting from registration up to closing remarks. Displays exactly **8 high-end technical talks** and schedules a dedicated **60-minute buffet lunch break** along with several refreshments sessions.
2. **Zero-Latency Real-time Search**: Fast, client-side, real-time filtering. Users can type in the search bar to filter instantly by **speaker, talk title, role, company, or description**.
3. **Interactive Category Filtering**: Clickable pills allow users to isolate sessions matching **AI & Data Analytics** (Category 1) or **Cloud Infrastructure & Serverless** (Category 2). 
4. **Dynamic Countdown Widget**: An active header element displaying a real-time countdown (days, hours, minutes, seconds) ticking down until the conference launch on **August 15, 2026**.
5. **Seamless Theme Toggling (Light/Dark)**: Premium styling built with HSL variables. Persists the user's preference in `localStorage` and falls back to their OS theme if not configured.
6. **Native Premium Modals**: High-performance `<dialog>` modals with background blurring for viewing abstract details and detailed speaker LinkedIn bio cards. It implements standard accessibility keyboard triggers and safe click-outside-backdrop dismissals.
7. **Security-First Architecture**: 
   - Localhost-only binding (`127.0.0.1`).
   - Ephemeral secure session keying.
   - Robust Cross-Site Scripting (XSS) prevention with Jinja2 framework autoescaping and zero `innerHTML` usage in JavaScript (all DOM nodes are generated safely with standard `.textContent`).
   - Hardened headers (`X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`, and a strict `Content-Security-Policy`).

---

## 🛠️ Tech Stack

- **Backend**: Python 3.14+ with Flask (micro-web-framework)
- **Frontend**: Vanilla HTML5, modern CSS3 (Custom Variables, radial gradients, glassmorphism, responsive grid), and Vanilla ES6+ JavaScript.
- **Dependencies**: Exclusively uses standard Python dependencies managed in a local virtual environment. No bulky CSS or JS libraries, guaranteeing lightning-fast Largest Contentful Paint (LCP) and Interactive Response times.

---

## 📂 Project Structure

```
conference-website/
├── app.py                  # Main Flask backend application (routes & security headers)
├── data.py                 # Structured dummy database (metadata, speakers, talks)
├── requirements.txt        # Python dependency declaration
├── README.md               # Setup and development instructions
├── static/
│   ├── css/
│   │   └── style.css       # Core responsive stylesheet (dark-theme, transitions, layout)
│   └── js/
│       └── app.js          # Client-side dynamic search, countdown, and modal logic
└── templates/
    └── index.html          # Server-rendered semantic HTML (Jinja2)
```

---

## ⚙️ Setup & Installation Instructions

Follow these step-by-step instructions to set up, configure, and launch the application on your local machine:

### 1. Prerequisites
Ensure you have **Python 3.14+** (or Python 3.8+) installed. You can check your version by running:
```bash
python3 --version
```

### 2. Create a Python Virtual Environment
We recommend utilizing a virtual environment to isolate dependencies:
```bash
python3 -m venv .venv
```

### 3. Activate the Virtual Environment
Activate the environment based on your shell:
- **macOS / Linux (zsh, bash)**:
  ```bash
  source .venv/bin/activate
  ```
- **Windows (Command Prompt)**:
  ```cmd
  .venv\Scripts\activate.bat
  ```
- **Windows (PowerShell)**:
  ```powershell
  .venv\Scripts\Activate.ps1
  ```

### 4. Install Dependencies
Install the required packages. Note that we force direct PyPI queries if your environment defaults to a staging registry:
```bash
pip install --index-url https://pypi.org/simple -r requirements.txt
```

---

## 🏃 Running the Web Application

Launch the Flask server:
```bash
python app.py
```

- By default, the server runs on **`127.0.0.1:5001`**. We run on Port `5001` because macOS reserves Port `5000` for its AirPlay Receiver service, causing immediate address-in-use conflicts.
- Open your browser and navigate to: **[http://127.0.0.1:5001](http://127.0.0.1:5001)**

---

## ✏️ Making Future Changes

### Adding or Modifying Talks and Speakers
The conference schedule, speaker biographies, categories, and core metadata are maintained entirely in **`data.py`**.
- To add a speaker, edit or add a speaker object inside any event dictionary:
  ```python
  {
      "first_name": "Jane",
      "last_name": "Doe",
      "role": "Cloud Security Researcher",
      "company": "Google Cloud",
      "linkedin_url": "https://www.linkedin.com/in/jane-doe"
  }
  ```
- To schedule additional talks, insert a new event dictionary in the `EVENTS` list. Ensure that your event specifies `"type": "talk"` and lists a maximum of **2 speakers** to respect the schedule constraints.

### Modifying Styles or Themes
Global colors, shadows, border radii, and visual sizing are driven by custom CSS properties defined in **`static/css/style.css`**.
- To adjust the brand accent or background colors, modify the HSL coordinates under the `:root` pseudo-selector (for Dark mode) and `html[data-theme="light"]` selector (for Light mode):
  ```css
  :root {
      --bg-color: hsl(222, 47%, 8%); /* Dark background */
      --gcp-blue: hsl(217, 89%, 61%); /* Google Blue */
  }
  ```

### Extending Server Logic
If you want to add administrative endpoints (e.g., talk registration, user feedback, or speaker contact forms), update **`app.py`**:
- Always employ standard Jinja2 escaping for user inputs.
- Ensure any new form endpoints utilize proper CSRF protection.
- Ensure state-changing actions use secure methods like POST rather than GET.
