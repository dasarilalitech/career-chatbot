# AI Study and Career Assistant

A Flask-based student chatbot for studies, career guidance, roadmaps, quizzes, dashboards, website reading, videos, and optional real AI.

## Features

- User registration and login
- Study/career-only chatbot mode
- Optional OpenAI or Gemini API support
- Career recommendation profile
- Career roadmaps with skills, tools, projects, roles, salary ideas, and interview prep
- YouTube learning links, Coursera, freeCodeCamp, roadmap.sh, and official resources
- Student dashboard with goals, bookmarks, history, and quiz results
- Skill quizzes: career, Python, aptitude, communication, UI/UX
- Better URL reading for study/career websites
- Admin panel for users, resources, and message cleanup
- CSRF checks, password hashing, email validation, rate limiting, reset-token demo, and debug-off default
- Voice input
- Voice output
- User chat history

## Run Locally

```bash
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Optional Real AI

Set environment variables before running:

```bash
set OPENAI_API_KEY=your_key
set LLM_PROVIDER=openai
set OPENAI_MODEL=gpt-4.1-mini
```

Or for Gemini:

```bash
set LLM_PROVIDER=gemini
set GEMINI_API_KEY=your_key
```

Admin access:

```bash
set ADMIN_EMAIL=your_email@example.com
```

Register with that email to become admin.

You can also create a `.env` file from `.env.example`. The app reads `.env` automatically, and `.env` is ignored by Git.

Note: `users.db` is created locally by the app and is not committed to Git.
