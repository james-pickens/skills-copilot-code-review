# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Sign up for activities
- View announcements in a banner at the top of the page (stored in the database)
- Teachers who are signed in can add, edit, and delete announcements

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Run the application:

   ```
   python app.py
   ```

3. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                                                                 |
| ------ | ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count                                         |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up for an activity                                                                                     |
| GET    | `/announcements`                                                  | Get announcements that are currently active (public, used by the banner)                                    |
| GET    | `/announcements/manage?teacher_username=...`                      | Get all announcements, including scheduled and expired ones (teacher only)                                  |
| POST   | `/announcements?teacher_username=...`                             | Create an announcement. Body: `message` (1–280 chars), optional `start_date`, required `expiration_date` (teacher only) |
| PUT    | `/announcements/{announcement_id}?teacher_username=...`           | Update an announcement using the same body as POST (teacher only)                                           |
| DELETE | `/announcements/{announcement_id}?teacher_username=...`           | Delete an announcement (teacher only)                                                                       |

Dates use the `YYYY-MM-DD` format. An announcement is shown from its `start_date` (or immediately if none is set) through its `expiration_date`, inclusive. The expiration date can't be in the past.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

3. **Announcements** - Stored in the `announcements` MongoDB collection:
   - Message
   - Optional start date
   - Expiration date

All data is stored in memory, which means data will be reset when the server restarts.
