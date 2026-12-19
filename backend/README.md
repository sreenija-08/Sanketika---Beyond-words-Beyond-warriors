# Sanketika — Backend Foundation

> **Scalable, Production-Ready Backend Architecture for AI-Powered Accessibility Platform**  
> Built with Python 3.11, FastAPI, SQLAlchemy 2.0, MySQL, JWT Authentication, Pydantic v2, and Alembic Migrations.

---

## 🛠️ Technology Stack

| Layer | Component | Description |
| :--- | :--- | :--- |
| **Language & Runtime** | **Python 3.11** | Modern, strictly typed asynchronous Python backend. |
| **Web Framework** | **FastAPI** | High-performance async REST API with Pydantic v2 data validation. |
| **Database & ORM** | **MySQL 8.0+ & SQLAlchemy 2.0** | Relational database with connection pooling and auto-reconnect (`PyMySQL`). |
| **Database Migrations**| **Alembic** | Automated database schema versioning and schema migrations. |
| **Authentication** | **JWT & Passlib (Bcrypt)** | Stateless Bearer token authentication and cryptographically secure password hashing. |
| **Configuration** | **Pydantic-Settings** | Type-safe environment variable management reading `.env`. |
| **Logging & Interceptors** | **Structured Python Logging** | Production request execution timing and route audit logging. |

---

## 📂 Folder Structure

```
backend/
│
├── app/
│   ├── api/                     # REST API Route Controllers
│   │   ├── __init__.py          # API v1 Router Aggregator
│   │   ├── deps.py              # JWT Authentication & Database Session Dependencies
│   │   ├── auth.py              # Register, Login, and Profile Endpoints
│   │   ├── users.py             # User Management & Profile Updates
│   │   ├── conversations.py     # Conversation History Endpoints
│   │   ├── lessons.py           # Curriculum Lessons Endpoints
│   │   ├── progress.py          # Learning Progress Endpoints
│   │   ├── quizzes.py           # Quiz Results Endpoints
│   │   └── practice.py          # Practice Attempts Endpoints
│   │
│   ├── models/                  # SQLAlchemy ORM Database Models
│   │   ├── __init__.py          # Model Registry for Metadata
│   │   ├── user.py              # Users Model
│   │   ├── lesson.py            # Lessons Model
│   │   ├── progress.py          # LearningProgress Model
│   │   ├── quiz.py              # QuizResults Model
│   │   ├── conversation.py      # ConversationHistory Model
│   │   └── practice.py          # PracticeAttempts Model
│   │
│   ├── schemas/                 # Pydantic v2 Request & Response Schemas
│   │   ├── __init__.py
│   │   ├── auth.py              # RegisterRequest, LoginRequest, Token
│   │   ├── user.py              # UserResponse, UserProfileResponse, UserUpdate
│   │   ├── lesson.py            # LessonCreate, LessonUpdate, LessonResponse
│   │   ├── progress.py          # ProgressUpdate, ProgressResponse
│   │   ├── quiz.py              # QuizResultCreate, QuizResultResponse
│   │   ├── conversation.py      # ConversationCreate, ConversationResponse
│   │   └── practice.py          # PracticeAttemptCreate, PracticeAttemptResponse
│   │
│   ├── services/                # Business Logic & CRUD Operations
│   │   ├── __init__.py
│   │   ├── auth_service.py      # Registration & Bcrypt Verification
│   │   ├── user_service.py      # User Profile Management
│   │   ├── lesson_service.py    # Lesson Management
│   │   ├── progress_service.py  # User Progress Tracking
│   │   ├── quiz_service.py      # Quiz Score Submissions
│   │   ├── conversation_service.py # Dialogue Message Archiving
│   │   └── practice_service.py  # Sign Practice Logging
│   │
│   ├── database/                # Database Engine & Connection Pool
│   │   ├── __init__.py
│   │   ├── base.py              # DeclarativeBase instance
│   │   └── session.py           # MySQL Connection Engine & get_db Dependency
│   │
│   ├── core/                    # Core Configuration, Security & Errors
│   │   ├── __init__.py
│   │   ├── config.py            # Settings (Pydantic BaseSettings)
│   │   ├── security.py          # Bcrypt Hashing & JWT Token Encoders
│   │   ├── logging.py           # Structured Logging Setup
│   │   └── exceptions.py        # Centralized HTTP App Exceptions
│   │
│   ├── utils/                   # Shared Helper Utilities
│   │   ├── __init__.py
│   │   └── helpers.py           # Standardized API response wrappers
│   │
│   └── main.py                  # FastAPI Application Entrypoint
│
├── alembic/                     # Alembic Database Migrations
│   ├── versions/                # Migration Version Scripts
│   │   └── 0001_sanketika_foundation_tables.py
│   ├── env.py                   # Migration Environment Configuration
│   └── script.py.mako           # Migration Template
├── alembic.ini                  # Alembic Configuration File
│
├── scripts/
│   └── init_db.py               # Table Initialization & Test Data Seeder
│
├── requirements.txt             # Lean Foundation Dependencies
├── .env                         # Local Environment Configuration
├── .env.example                 # Environment Template
└── README.md                    # Project Architecture Guide
```

---

## 🗄️ Database Tables Schema

### 1. `users`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INT | Primary Key, Auto Increment | Unique user identifier |
| `name` | VARCHAR(150) | NOT NULL | User full name |
| `email` | VARCHAR(255) | NOT NULL, UNIQUE, INDEX | Login email address |
| `password_hash` | VARCHAR(255) | NOT NULL | Bcrypt hashed password |
| `created_at` | DATETIME | NOT NULL, DEFAULT NOW() | Account creation timestamp |

### 2. `lessons`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INT | Primary Key, Auto Increment | Unique lesson identifier |
| `title` | VARCHAR(200) | NOT NULL | Lesson title |
| `description` | TEXT | NULLABLE | Curriculum module overview |
| `category` | VARCHAR(100) | NOT NULL, INDEX | Healthcare, Emergency, Transit, etc. |
| `video_url` | VARCHAR(500) | NULLABLE | Instructional video link |

### 3. `learning_progress`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INT | Primary Key, Auto Increment | Unique progress record ID |
| `user_id` | INT | NOT NULL, Foreign Key (`users.id`) | Enrolled user ID |
| `lesson_id` | INT | NOT NULL, Foreign Key (`lessons.id`) | Curriculum lesson ID |
| `completion_percentage` | FLOAT | NOT NULL, DEFAULT 0.0 | Lesson completion percentage (0 - 100) |
| `completed` | BOOLEAN | NOT NULL, DEFAULT FALSE | Completion status flag |
| *Constraint* | UNIQUE (`user_id`, `lesson_id`) | Ensures single tracking record per user per lesson |

### 4. `quiz_results`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INT | Primary Key, Auto Increment | Unique result identifier |
| `user_id` | INT | NOT NULL, Foreign Key (`users.id`) | Student user ID |
| `quiz_score` | FLOAT | NOT NULL | Score obtained |
| `total_questions` | INT | NOT NULL | Total questions in assessment |
| `submitted_at` | DATETIME | NOT NULL, DEFAULT NOW() | Submission timestamp |

### 5. `conversation_history`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INT | Primary Key, Auto Increment | Unique message ID |
| `user_id` | INT | NULLABLE, Foreign Key (`users.id`) | Associated user (or anonymous) |
| `sender_type` | VARCHAR(50) | NOT NULL | `deaf_user` or `hearing_user` |
| `message` | TEXT | NOT NULL | Text transcript or sign gloss |
| `source_type` | VARCHAR(50) | NOT NULL | `sign`, `speech`, or `text` |
| `timestamp` | DATETIME | NOT NULL, DEFAULT NOW() | Message timestamp |

### 6. `practice_attempts`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INT | Primary Key, Auto Increment | Unique attempt log ID |
| `user_id` | INT | NOT NULL, Foreign Key (`users.id`) | Practicing user ID |
| `sign_name` | VARCHAR(100) | NOT NULL, INDEX | Name of signed gesture (e.g. Doctor) |
| `confidence_score` | FLOAT | NOT NULL | Recognition confidence (0.0 - 1.0) |
| `attempt_date` | DATETIME | NOT NULL, DEFAULT NOW() | Practice timestamp |

---

## 🚀 Setup & Installation

### 1. Configure MySQL Database
```sql
CREATE DATABASE sanketika_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'sanketika_user'@'localhost' IDENTIFIED BY 'sanketika_secure_password';
GRANT ALL PRIVILEGES ON sanketika_db.* TO 'sanketika_user'@'localhost';
FLUSH PRIVILEGES;
```

### 2. Set Up Virtual Environment & Install Dependencies
```bash
cd backend
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\Activate.ps1

# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and verify database credentials:
```bash
cp .env.example .env
```

### 4. Run Alembic Database Migrations
```bash
alembic upgrade head
```

Alternatively, initialize and seed default test data:
```bash
python scripts/init_db.py
```
* **Default Administrator:** `admin@sanketika.ai` / `Admin@Sanketika2026`

### 5. Start the Server
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## 📡 API Endpoints Directory (`/api/v1`)

### Authentication & Profile (`/api/v1/auth`)
* `POST /api/v1/auth/register` — Register a new user with bcrypt password hashing.
* `POST /api/v1/auth/login` — Authenticate and receive a signed JWT access token.
* `GET /api/v1/auth/profile` — Get profile for authenticated user.
* `GET /api/v1/auth/me` — Alias for profile endpoint.

### Users (`/api/v1/users`)
* `GET /api/v1/users/` — List all registered users.
* `GET /api/v1/users/{id}` — Get user profile by ID.
* `GET /api/v1/users/me` — Get current profile.
* `PUT /api/v1/users/me` — Update current profile.

### Curriculum Lessons (`/api/v1/lessons`)
* `GET /api/v1/lessons/` — List all curriculum lessons (supports `?category=` filter).
* `GET /api/v1/lessons/{id}` — Get single lesson details.
* `POST /api/v1/lessons/` — Create a new lesson.
* `PUT /api/v1/lessons/{id}` — Update lesson details.
* `DELETE /api/v1/lessons/{id}` — Delete a lesson.

### Learning Progress (`/api/v1/progress`)
* `GET /api/v1/progress/` — Get learning progress entries for authenticated user.
* `GET /api/v1/progress/lesson/{lesson_id}` — Get progress on a specific lesson.
* `POST /api/v1/progress/lesson/{lesson_id}` — Update or initialize completion percentage.

### Quiz Results (`/api/v1/quizzes`)
* `POST /api/v1/quizzes/results` — Record a quiz submission score.
* `GET /api/v1/quizzes/results/me` — List past quiz scores for authenticated user.
* `GET /api/v1/quizzes/results` — List all quiz results.

### Conversation History (`/api/v1/conversations`)
* `POST /api/v1/conversations/` — Record an interaction message (`deaf_user` or `hearing_user`).
* `GET /api/v1/conversations/` — List conversation history messages.
* `GET /api/v1/conversations/me` — List conversation history for authenticated user.

### Practice Attempts (`/api/v1/practice`)
* `POST /api/v1/practice/attempts` — Record an evaluated sign practice attempt.
* `GET /api/v1/practice/attempts/me` — List practice attempts for authenticated user.
* `GET /api/v1/practice/attempts` — List all practice attempts.

---

## 📖 Interactive Documentation
* **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
* **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)
* **Health Check:** [http://localhost:8000/health](http://localhost:8000/health)
