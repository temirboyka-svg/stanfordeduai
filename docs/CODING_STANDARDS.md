# Stanford EduAI Coding Standards

## General Principles

1. Code must be readable.
2. Code must be maintainable.
3. Avoid duplication.
4. Follow Django best practices.
5. Security first.

---

# Python Standards

Follow PEP8.

Example:

Good:

def get_user_profile(user):
return UserProfile.objects.get(user=user)

Bad:

def GetUserProfile(u):
return UserProfile.objects.get(user=u)

---

# Naming Convention

Models:
PascalCase

Examples:

Course
Lesson
AssignmentSubmission

Functions:
snake_case

Examples:

submit_assignment()
send_telegram_message()

Variables:
snake_case

Examples:

lesson_progress
telegram_chat_id

Constants:
UPPER_CASE

Examples:

AI_PROVIDER
GROQ_MODEL
OPENROUTER_MODEL
MAX_SCORE

---

# Views

Rules:

* Keep views thin.
* Move business logic into services.
* Use get_object_or_404().
* Handle exceptions properly.

Bad:

lesson = Lesson.objects.get(id=id)

Good:

lesson = get_object_or_404(Lesson, id=id)

---

# Models

Rules:

* Add verbose_name where useful.
* Add **str** methods.
* Keep models focused.

---

# Templates

Rules:

* Avoid business logic in templates.
* Use reusable components.
* Keep templates clean.

---

# CSS

Rules:

* Use modular CSS.
* Avoid duplicate styles.
* Use variables.

Structure:

css/
├── base.css
├── variables.css
├── components/
├── pages/

---

# Security

Never commit:

* SECRET_KEY
* BOT_TOKEN
* API KEYS
* DATABASE PASSWORDS

Always use ENV variables.

---

# Git Commits

Format:

feat: add mentor notifications
fix: assignment submission bug
refactor: split views into services
docs: update architecture

---

# Testing

Every new feature should include:

* happy path testing
* error handling testing
* permission testing

---

# Code Review Checklist

Before merge:

✓ No secrets committed
✓ No duplicate code
✓ No DEBUG code
✓ Error handling exists
✓ Security checked
