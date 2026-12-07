# Placement Cell Blog & Dual AI Assistants (Django 5.2)

**Workshop:** *Django Essentials: From Fundamentals to Real-World Projects with AI & LLM Integration With RAG*  
**Organised by:** upGrad

A Django 5.2 web application built for the Sunrise Institute of Technology Placement Cell workshop. It combines a full-featured multi-user blog with **two AI chatbots** so students can compare a normal LLM against Retrieval-Augmented Generation (RAG).

## What the Two Chatbots Do

1. **General Gemini Assistant (`/assistant/general/`)**
   - Acts like a *closed-book exam*: sends your question and up to 6 turns of session chat history directly to Gemini (`GEMINI_CHAT_MODEL`).
   - Answers from general career knowledge only — it does **not** know college-specific rules, CGPA cutoffs, or visiting company packages.

2. **Placement Assistant (RAG) (`/assistant/placement/`)**
   - Acts like an *open-book exam*: follows **Load -> Chunk -> Embed -> Store** (once) and **Embed Query -> Search Top-K -> Build Prompt -> Generate** (per question).
   - Searches Sunrise Institute's placement documents in `chatbot/knowledge/` using cosine similarity (`numpy`) over Gemini embeddings (`GEMINI_EMBED_MODEL`), tells Gemini to answer **only** from retrieved context, and displays source badges under each reply.
   - If the best similarity score is below `RAG_MIN_SCORE`, it skips the LLM call and informs the user that no matching information was found.

## Setup Instructions

Run commands from the `myproject/` folder:

1. **Create and activate the virtual environment**
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```

2. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   - Copy `.env.example` to `.env`:
     ```powershell
     copy .env.example .env
     ```
   - Open `.env`, set `DJANGO_SECRET_KEY` to a random string, paste your Gemini API key after `GEMINI_API_KEY=`, and save.

4. **Apply database migrations and create an admin user**
   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

5. **Index the placement knowledge documents**
   ```powershell
   python manage.py ingest_knowledge
   ```

6. **Run the development server**
   ```powershell
   python manage.py runserver 127.0.0.1:8000
   ```
   (Or run `run_server.bat` on Windows.)

## Project URLs

| URL | Name | Description |
| --- | --- | --- |
| `/` | `blog:post_list` | Published blog posts with search & pagination |
| `/category/<slug>/` | `blog:category_posts` | Published posts filtered by category |
| `/post/new/` | `blog:post_create` | Create a post (login required) |
| `/post/<slug>/` | `blog:post_detail` | Post details and approved comments |
| `/post/<slug>/edit/` | `blog:post_update` | Edit own post (author only) |
| `/post/<slug>/delete/` | `blog:post_delete` | Delete own post (author only, POST) |
| `/my-posts/` | `blog:my_posts` | Author's published posts and drafts (login required) |
| `/signup/` | `blog:signup` | User registration |
| `/login/` | `blog:login` | User login |
| `/logout/` | `blog:logout` | User logout (POST) |
| `/assistant/` | `chatbot:assistant_home` | Side-by-side comparison landing page |
| `/assistant/general/` | `chatbot:general_chat` | Chatbot 1: General Gemini Assistant (login required) |
| `/assistant/general/send/` | `chatbot:general_send` | JSON POST endpoint for General chat |
| `/assistant/placement/` | `chatbot:placement_chat` | Chatbot 2: Placement RAG Assistant (login required) |
| `/assistant/placement/send/` | `chatbot:placement_send` | JSON POST endpoint for Placement RAG chat |
| `/admin/` | `admin:index` | Django Admin (posts, categories, comments, documents, chunks) |

## Adding New Knowledge Documents & Re-Indexing

1. Add a new `.md` or `.txt` file inside `chatbot/knowledge/` (include a `# Title` heading on the first line).
2. Re-run the indexing pipeline:
   ```powershell
   venv\Scripts\python.exe manage.py ingest_knowledge
   ```
   This runs **Load -> Chunk -> Embed -> Store** cleanly without creating duplicate chunks.
3. Alternatively, you can edit a `KnowledgeDocument` in `/admin/` and run the **"Re-index selected documents"** admin action.

## Running Automated Tests

All Gemini API calls are mocked in the test suite (`unittest.mock`):

```powershell
python manage.py check
python manage.py makemigrations --check
python manage.py test
```

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
