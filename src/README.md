# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Sign up for activities
- View database-backed announcements during their publication dates
- Signed-in teachers can create, edit, and delete announcements from the header dialog

## Getting Started

Run these commands from the repository root.

1. Install the dependencies:

   ```
   pip install -r requirements.txt
   ```

2. Run the application:

   ```
   uvicorn src.app:app --reload
   ```

3. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up for an activity                                             |
| GET    | `/announcements` | List announcements active today (public) |
| GET    | `/announcements/manage` | List all announcements, including scheduled and expired (sign-in required) |
| POST   | `/announcements` | Create an announcement (sign-in required) |
| PUT    | `/announcements/{id}` | Replace an announcement's message and dates (sign-in required) |
| DELETE | `/announcements/{id}` | Delete an announcement; returns 204 (sign-in required) |
| POST   | `/auth/login?username=...&password=...` | Sign in and issue an HttpOnly session cookie |
| GET    | `/auth/check-session` | Verify the session cookie; a username alone is no longer sufficient |
| POST   | `/auth/logout` | Revoke the current session and clear its cookie |

Announcement create/update requests use JSON:

```json
{
  "message": "Club registration is open!",
  "start_date": null,
  "expiration_date": "2027-01-31"
}
```

Messages must contain 1–1000 characters after trimming. Expiration is required;
start is optional and cannot follow expiration. Dates use `YYYY-MM-DD` in UTC.
Announcements are visible from their start date (or immediately if omitted)
through the expiration date, inclusive. Expired announcements remain available
in the management dialog. Responses contain `id`, `message`, `start_date`, and
`expiration_date`. Invalid input returns 422, missing authentication returns 401,
unknown IDs return 404, and database failures return a generic 503 without
exposing internal details (logged server-side).

Announcement mutations and logout require the same-origin
`X-Requested-With: Mergington` header. Sessions expire after eight hours, persist
in MongoDB, and are revoked on logout. Cookies are HttpOnly, SameSite=Strict,
and Secure when served over HTTPS. Existing activity endpoints retain their
current authentication interface.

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

3. **Announcements** - Uses a MongoDB-generated identifier:
   - Message
   - Optional start date
   - Required expiration date

Data is persisted in MongoDB at `mongodb://localhost:27017/`, in the
`mergington_high` database. MongoDB must be running before starting the API.
Initialization seeds an example announcement, expiring 30 days later, only
when the announcement collection does not yet exist. Deleting all announcements
does not restore the example on restart.
