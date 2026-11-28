# Stanford EduAI Architecture

## System Overview

Stanford EduAI follows a modular Django architecture.

---

# Main Modules

## Authentication

User
UserProfile

Future roles:

* Student
* Mentor
* Teacher
* Admin

---

## LMS Core

Course
Lesson
LessonMaterial

Relationships:

Course
└── Lesson
└── Material

---

## Assessment Module

Test
Result

Workflow:

Lesson
→ Test
→ Result
→ Progress Update

---

## Progress Module

LessonProgress

Tracks:

* completed lessons
* progress percentage
* unlock logic

---

## Mentor Module

LessonQuestion
LessonAnswer
MentorNotification

Workflow:

Student
→ Question
→ Mentor
→ Answer
→ Notification

---

## Assignment Module

Assignment
AssignmentSubmission
AssignmentReply

Workflow:

Assignment
→ Submission
→ Review
→ Score

---

## Certificate Module

Certificate Generation

Current:

* PDF generation
* QR support

Future:

* Verification page
* Public certificate validation

---

## Telegram Module

Notifications:

* Mentor replies
* Assignment status
* Test results

---

## AI Module

Current:

* OpenRouter integration

Future:

AI Tutor
AI Reviewer
AI Learning Assistant
AI Analytics

---

# Planned Architecture V2

Category
└── Course
└── Lesson
├── Test
├── Assignment
└── Material

User
└── Role

Role:

* Student
* Mentor
* Teacher
* Admin

---

# Storage

Current:

Railway filesystem

Future:

Cloudinary
or
AWS S3

---

# API Strategy

Future:

Django REST Framework

Authentication:
JWT

Consumers:

* Flutter Mobile App
* Telegram Bot
* Web Frontend
