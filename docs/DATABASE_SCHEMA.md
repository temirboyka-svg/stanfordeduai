# Stanford EduAI Database Schema

## User Management

### User

Django built-in authentication model.

### UserProfile

Fields:

* user
* telegram_chat_id
* phone
* avatar
* bio

Future:

* role
* learning_streak
* xp_points

---

## Course System

### Course

Fields:

* id
* title
* description
* image


Future:

* category
* slug
* level
* duration

### Lesson

Fields:

* course
* title
* content
* video_url
* order

Relationship:

Course
└── Lesson

### LessonMaterial

Fields:

* lesson
* title
* file

---

## Assessment

### Test

Fields:

* lesson
* question
* options
* correct_answer

### Result

Fields:

* user
* lesson
* score
* percentage

Unique:
(user, lesson)

---

## Progress Tracking

### LessonProgress

Fields:

* user
* lesson
* completed
* completed_at

---

## Mentor System

### LessonQuestion

Fields:

* user
* lesson
* question
* status

### LessonAnswer

Fields:

* question
* mentor
* answer

### MentorNotification

Fields:

* mentor
* question
* is_read

---

## Assignment System

### Assignment

Fields:

* lesson
* title
* description

### AssignmentSubmission

Fields:

* assignment
* student
* file
* score
* status

### AssignmentReply

Fields:

* submission
* mentor
* comment

---

## Contact Module

### Contact

Fields:

* name
* email
* subject
* message

---

## Future Tables

Category
Badge
Achievement
CertificateVerification
Notification
ActivityLog
RolePermission
