# Stanford EduAI API Specification

Version: v1

Base URL:

/api/v1/

---

# Authentication

POST /auth/login/

Response:

{
"access": "...",
"refresh": "..."
}

---

# Courses

GET /courses/

Returns all courses.

GET /courses/{id}/

Returns single course.

GET /courses/{id}/lessons/

Returns course lessons.

---

# Lessons

GET /lessons/{id}/

Returns lesson details.

POST /lessons/{id}/complete/

Marks lesson completed.

---

# Tests

GET /lessons/{id}/tests/

POST /tests/submit/

Request:

{
"lesson_id": 1,
"answers": [...]
}

Response:

{
"score": 85,
"percentage": 85
}

---

# Assignments

GET /assignments/

POST /assignments/{id}/submit/

Multipart upload.

GET /submissions/me/

Returns student submissions.

---

# Mentor

POST /questions/

Create question.

GET /questions/me/

Student questions.

POST /answers/

Mentor answers.

---

# Progress

GET /progress/

Returns learning progress.

---

# Certificates

GET /certificates/

GET /certificates/{id}/download/

---

# AI

POST /ai/chat/

Request:

{
"message": "Python nima?"
}

Response:

{
"response": "..."
}
