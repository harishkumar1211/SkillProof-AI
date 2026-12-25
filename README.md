# SkillProof AI

Practice a software job inside a fictional e-commerce team. Pick a role, read a ticket from Maya, fix a Python function or SQL query, run checks, explain the result in a stand-up and export your passing solutions to Markdown.

## Upgrade from the single-user edition

1. Stop the old server. Keep the original folder as a backup. Extract this release into a different folder.
2. Before launching the new app, copy only **progress.sqlite3** from the old project into the new folder beside app.py. Skip this step if you want a fresh start. Unsaved browser-only edits cannot be imported.
3. Start the new launcher. If saved work is detected, enter the private import code shown in that terminal. It changes whenever you restart before setup finishes.
4. Create your administrator account. The application copies the original drafts, results, conversations and stand-ups to that account in one transaction. Other accounts start empty. The old tables remain in the database as a backup.
5. Check your tasks in both roles before retiring the older version. Keep database files and old copies private.

## Start on Windows

1. Extract the ZIP to a writable folder such as Documents. Open the extracted SkillProof-AI folder.
2. Install Python 3.12 if needed. Select **Add Python to PATH** in the installer.
3. Double-click **Start-SkillProof.bat**. The first launch creates a project-specific environment and downloads the Python packages plus their dependencies. Keep the terminal open.
4. Your browser opens [SkillProof AI](http://127.0.0.1:5050). Choose **Create administrator** with your name, email and a unique password of 12 to 128 characters. There are no default login credentials. Save the one-time recovery key privately. Then click **Start task**.
5. Press Ctrl+C in the terminal to stop the app. Use the same launcher to come back.

The React interface, icons, font and Monaco editor are already built. Normal use needs no Node.js, API key or cloud account. The default coach works offline after setup.

## Accounts and recovery

The first account is the local administrator. Complete that step yourself before sharing access. Choose **Sign out → Create account** to register additional students. Each account has its own dashboard, drafts, submissions, team history, reflections and portfolio. Admin dashboard shows names, emails, verification status and progress totals. It does not expose code or chat content. Keep signing out between users on a shared browser. Close downloaded portfolios before handing over a device.

**Forgot password?** accepts the email and recovery key shown on registration. A successful reset signs out existing sessions and issues a new key. Keep it in a password manager. Losing both the key and access to a verified email makes self-service recovery unavailable. Google-only accounts use Google for recovery.

### Optional email verification and reset codes

Password sign-in works without mail configuration. To send real messages, set the following environment variables in a local PowerShell window using your own SMTP provider. Supply secrets privately in your environment. Do not commit credentials or post them in chat.

~~~powershell
$env:SP_SMTP_HOST = "smtp.example.com"
$env:SP_SMTP_PORT = "465"
$env:SP_SMTP_FROM = "sender@example.com"
$env:SP_SMTP_USER = "sender@example.com"
$env:SP_SMTP_PASSWORD = [System.Net.NetworkCredential]::new("", (Read-Host "SMTP app password" -AsSecureString)).Password
.\Start-SkillProof.bat
~~~

Port 465 uses TLS on connection. Other ports such as 587 require STARTTLS. Use your provider’s real SMTP host, authorized sender and app password. Under **Settings**, click **Send verification email** and enter the code. Only verified password accounts can request a password reset email. Codes expire in 15 minutes. A newer code replaces the previous one for the same purpose.

### Optional Google sign-in

Create a Web application OAuth client in your own Google Cloud project, configure the consent screen and add **http://localhost:5050** to the authorized JavaScript origins. Add any test users required by your project. The integrated button uses a popup and needs only the public client ID. Use the actual port if you changed it. Finish the initial administrator setup with a password first.

~~~powershell
$env:SP_GOOGLE_CLIENT_ID = "your-web-client-id.apps.googleusercontent.com"
.\Start-SkillProof.bat
~~~

Use the localhost address opened by this launcher. After signing out, **Continue with Google** can create a student account or sign in with an existing Google identity. Google accounts are identified by their verified subject identifier. Password accounts and Google accounts sharing an email are never auto-linked. Use the original method for that address. The optional Google button requires internet access and loads the Google Identity Services script. Both email and Google settings can be supplied in the same terminal before launching. Environment changes apply to that terminal session.

## Run from VS Code

Open the folder containing app.py. In a Windows PowerShell terminal run the following commands.

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --open
~~~

On macOS or Linux with Python 3.11 or newer, use the following commands.

~~~bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py --open
~~~

## A two-minute interview demo

* Open **SP-101**. Run the starter code. A ₹100 cart with coupons of 20% and 10% returns ₹80 because the original function reads only index zero. The second coupon should apply to the remaining ₹80, yielding ₹72.
* Ask Leo for a hint. Replace the conditional with a loop that multiplies the running balance by one minus the current percentage divided by 100. Round once at the end.
* Run the two samples, then submit. Discuss why a test on an empty coupon list is useful and why a 100% discount must reduce the balance to zero.
* After five passing checks, join the stand-up. Explain the difference between a sequential discount and a summed percentage. Export the portfolio to show the passing code and reflection.
* Switch to **SQL Analyst**. Open SP-201 and run the starter query. Explain how you would filter paid orders and break ties by ID.
* Explain the isolation boundary and score calculation in your own words. Build a new ticket and add an edge case before putting the project on a résumé. Present this as a simulated practice project. Be clear about which portions you implemented, changed and tested.

Reference solutions for the five Python assignments are in test_skillproof.py. Try the tickets first.

## Features and scoring

| Python Developer | SQL Analyst |
| --- | --- |
| SP-101 · Checkout discounts | SP-201 · Successful payments |
| SP-102 · Reorder threshold | SP-202 · Customer revenue |
| SP-103 · Event deduplication | SP-203 · Customers without sales |
| SP-104 · Refund reconciliation | SP-204 · Repeat buyers |
| SP-105 · Sliding windows | SP-205 · Top buyers by city |

**Run tests** evaluates two visible cases. **Submit** evaluates those two and three additional cases. Each passing check earns 20 points. A perfect submission unlocks the portfolio entry and stand-up. The passport averages the best five task scores in the selected role, counting unattempted tasks as zero. Later attempts never erase a passing solution. A later perfect submission replaces the exported code. Update the reflection if you change your approach.

A first-attempt pass raises the recommended difficulty by one level. Two attempts keep it steady. Three or more lower it. The nearest available level is used, with unfinished work taking priority. You can choose any ticket directly. Time targets start on first open and carry no penalty.

The review is separate from the test score. Five checks cannot establish general code correctness, employability or authorship. All data and teammates are fictional. Exercises and hidden answers ship in the source, so this is for self-study.

## Coaching modes

The offline coach uses weighted word overlap to select among nine intents, task hints, pattern checks and topic matching for stand-ups. It handles questions such as “Give me a hint” and “What edge cases should I test?” It has limited language understanding and does not train a model or generate free-form answers.

For generative review, chat and stand-up feedback, optionally run Ollama with a chat-capable model on this computer. Use the exact installed model name from your own setup. Set the environment variable in PowerShell before starting the server, replacing the placeholder.

~~~powershell
$env:SKILLPROOF_MODEL = "your-installed-model-name"
.\Start-SkillProof.bat
~~~

The app sends the relevant task, code, recent chat or reflection to the local Ollama service at 127.0.0.1 on port 11434. Use a locally hosted model if the content should remain on your computer. A failed model request falls back to offline guidance. Feedback labels identify the source. Model output cannot change your score or run commands. To disable it, close the terminal and launch normally without that variable.

Stand-up read-aloud and dictation use browser speech features when supported. Dictation is optional and your browser may process audio remotely. Typing works without microphone access.

## How it works

* **web/index.jsx** contains the React dashboard, task list, chat, Monaco workspace, stand-up and growth views. **static/** contains the built assets, CSS and illustrations.
* **app.py** serves the UI and JSON API through Flask and Waitress. SQLAlchemy persists drafts, attempts, passing solutions, conversations and reflections in progress.sqlite3. All learning records are scoped to the signed-in account. The browser stores role and notification preferences per account. Drafts are sent to the server after a short pause. Wait for Saved before closing the editor.
* **accounts.py** and **web/accounts.jsx** implement accounts, onboarding, recovery and the admin dashboard. Passwords use Werkzeug scrypt. Random session IDs are stored as digests, with an eight-hour server expiry and an HttpOnly, SameSite Strict cookie for this loopback app. Recovery tokens are stored as digests. Account APIs use request header checks, request limits and administrator checks on the server.
* **missions.py** holds ticket definitions, sample datasets and grader cases. **coach.py** handles offline matching and the optional model call.
* **grader.py** runs in a separate child process with a four-second parent timeout. Python submissions use an AST interpreter with an operation budget and an explicit subset of Python. No general Python execution, imports, custom functions, unrestricted method access or filesystem operations are provided. Open **Editor guide** for supported constructs. Linux adds CPU and address-space limits. The Windows build has no OS-level memory cap.
* SQL exercises run against disposable in-memory SQLite databases. A database authorizer allows read-only queries over two tables and selected functions. Row counts, result size and query work are limited. Practice SQL uses SQLite semantics even if an alternative storage database is configured.

This version supports multiple accounts on one local installation. It binds to loopback. Anyone with direct access to the project folder or database can read saved work. Keep the database private. The grader is designed for local practice and lacks hardened multi-tenant isolation. Do not expose it as a public code execution service. Avoid pasting secrets into submissions or chat.

## Development and testing

Run the suite in the virtual environment. The suite uses a temporary database.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -v
~~~

For macOS or Linux use `.venv/bin/python -m unittest discover -v`. Google verification and SMTP delivery are mocked in tests. Tests cover account isolation, old workspace import, sign-out, reset codes, Google account collisions, administrator permissions, the ten assignments, starter failures, draft recovery, scoring, hidden output, input restrictions, coaching and model fallback.

For frontend changes install Node.js 22+ and run `npm ci` followed by `npm run build`. Reload the page. CSS and the HTML shell are edited directly in static/. The build creates app.js, avatar files, the editor runtime and the local font.

Optional storage for developers familiar with PostgreSQL is supported via a SQLAlchemy URL. Install psycopg with `python -m pip install "psycopg[binary]"` in the active virtual environment and set DATABASE_URL to a dedicated empty database using the postgresql+psycopg driver before launch. This does not migrate SQLite data. Leave DATABASE_URL unset for the tested local configuration.

## Troubleshooting

* **No browser window** — Open http://127.0.0.1:5050 manually while the terminal is running.
* **Port in use** — Stop the previous server or set `$env:PORT = "5051"` in PowerShell and launch from that terminal.
* **Installation failure** — Check the network, that the ZIP is extracted and that Python 3.12 is available. The manual commands show any errors.
* **Resume later** — Keep progress.sqlite3 in the same folder. Back it up while the server is stopped. Exclude it, your environment and any personal exports from Git.
* **Editor limitations** — Use the listed practice subset and keep code under 6,000 characters. Use Ctrl+Enter to run samples. For a complete Python runtime, develop locally in VS Code and submit a compatible solution.

Bundled assets and dependencies are credited in THIRD_PARTY.txt.
