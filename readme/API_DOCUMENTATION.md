# EduSmart API Documentation

Base URL: `http://localhost:5000`

---

## Authentication

### POST /register
Register a new user account.

**Request Body (JSON):**
```json
{
  "username": "Majeed",
  "email": "majeed@example.com",
  "password": "yourpassword",
  "age": "20",
  "eduType": "school",
  "eduDetails": "Class 10"
}
```
**Response:**
```json
{ "status": "success" }
{ "status": "error", "message": "Email already registered." }
```

---

### POST /login
Authenticate and create a session.

**Request Body (JSON):**
```json
{ "email": "majeed@example.com", "password": "yourpassword" }
```
**Response:**
```json
{
  "status": "success",
  "username": "Majeed",
  "email": "majeed@example.com",
  "user_id": 1
}
```

---

### POST /logout
Clear the current session.

**Response:** `200 OK`

---

## AI Solver

### POST /ai-solve
Solve a math problem using AI + SymPy engine.

**Request Body (JSON):**
```json
{ "problem": "solve 2x + 5 = 15" }
```
OR multipart/form-data with `image` file + optional `problem` text field.

**Response:**
```json
{
  "result": "x = [5]",
  "steps": "Step 1:\n...\nFinal Answer:\nx = 5"
}
```

**Fallback chain:**
1. SymPy evaluates math expressions directly
2. Google Gemini AI provides step-by-step explanation
3. Built-in knowledge base (20+ topics) when AI offline

---

## Calculator

### POST /calculate
Safely evaluate a mathematical expression using SymPy.

**Request Body (JSON):**
```json
{ "expression": "sqrt(16) + 3**2" }
```
**Response (success):**
```json
{ "result": "13" }
```
**Response (error):**
```json
{ "error": "Division by zero." }
```

**Supported functions:** `sqrt()`, `sin()`, `cos()`, `tan()`, `log()`, `ln()`, `abs()`, `pi`, `e`

---

### GET /calc-history
Returns the calculation history for the logged-in user.

**Response:**
```json
{
  "history": [
    { "expression": "6+9", "result": "15", "created_at": "2026-02-23T14:00:00" },
    { "expression": "sqrt(16)", "result": "4", "created_at": "2026-02-23T13:58:00" }
  ]
}
```

---

## Settings

### GET /settings/profile
Get the current user's profile data.

**Response:**
```json
{
  "username": "Majeed",
  "email": "majeed@test.com",
  "age": "20",
  "education_type": "school",
  "education_details": "Class 1"
}
```

### PUT /settings/profile
Update the user's display name.

**Request Body (JSON):**
```json
{ "username": "New Name" }
```
**Response:**
```json
{ "status": "success", "username": "New Name" }
```

---

## Error Responses

All endpoints return JSON errors in this format:
```json
{ "status": "error", "message": "Description of the error" }
```

HTTP status codes used:
- `200` — Success
- `400` — Bad request / missing fields
- `401` — Unauthorized (not logged in)
- `500` — Server error
