# HER-PACE

School sport & PE performance tracking for primary and high schools.

HER-PACE helps PE teachers and coaches log sessions, record performance test results and manage sports teams, while students view their own progress and manage their profiles.

## Features

- **PE session logging** - teachers log class PE lessons (duration, intensity, telemetry, notes) for one or many students at once.
- **Team management** - coaches create teams per sport department, build rosters and log training sessions and matches.
- **Daily wellness and readiness** - students submit daily check-ins, including rest days, and record multiple previous sessions with sRPE workload.
- **Wellness compliance and reminders** - coaches review team check-in compliance and risk flags; configurable daily reminders prompt athletes who have not checked in.
- **Workload & ACWR** - students can view their acute/chronic load, sport breakdown and recent sessions; coaches can view athlete and team-average trends.
- **Training monotony** - a separate seven-day workload consistency view for students and authorized staff.
- **Recovery and injury reporting** - athletes log recovery sessions and report injuries; authorized staff review and assess injury records, with an admin-managed injury-mechanism catalog.
- **Concussion referral** - the app links to Concusio and provides a QR code; concussion return-to-play management is not exposed in the UI.
- **Performance tracking** - record sport-specific test results and visualise trends per student over time.
- **Term-based performance assessments** - review imported test results by term, compare with team averages, see test guidance, and use only explicitly imported norms.
- **Sports & metrics catalog** - ships with Physical Education, Football (Soccer), Rugby, Cricket, Hockey, Swimming, Netball, Basketball, Athletics, Indoor hockey, Social soccer, Tennis, Squash, Waterpolo, Horse riding, Dance, Gymnastics, Cross country running, HYROX and Cycling. Coaches and admins can add new sports and metrics.
- **Student accounts** - students sign up, view their performance and edit their own profiles.
- **Role-based access** - admins and teachers/coaches have school-wide access to student profiles; students see their own data.
- **Modern UI** - white-first theme with dark mode and per-account accent colour customisation.

## Workload calculations

- Session load (sRPE AU) is `RPE × duration in minutes`. Multiple sessions on a calendar day are summed.
- Acute load is the sum of the target date and previous six days. Chronic load is the mean of the four weekly totals immediately before that acute window. ACWR is acute load divided by chronic load.
- ACWR is shown only when each of the 35 calendar days is represented by a wellness check-in or workload session and chronic load is non-zero. Missing session load on a tracked day counts as zero. Otherwise the API returns `insufficient_data` rather than a numeric ratio.
- Zones are configurable: below 0.8 is undertraining; 0.8–1.3 is the sweet spot; above 1.3 through 1.5 is moderate risk/caution; above 1.5 is overtraining. The 1.3–1.5 interpretation follows the client specification's requested caution band.
- Training monotony is calculated separately as the seven-day mean daily load divided by the population standard deviation of daily load. It is not included in the ACWR calculation.

The ACWR zone bounds can be configured with `ACWR_UNDERTRAINING_UPPER_BOUND`, `ACWR_SWEET_SPOT_UPPER_BOUND` and `ACWR_OVERTRAINING_LOWER_BOUND`.

## Recovery and injury reporting

- Athletes can record one or more recovery modalities per session: Active Isolated Stretching, Static stretching, Dynamic stretching, Foam roll, Compression socks, Compression boots, Bike ride, Recovery cool down walk and Ice bath. Authorized staff can review recovery history from the athlete profile.
- The athlete dashboard displays active coach-assigned prehab recommendations from the existing recovery API.
- An athlete injury submission records the date, context and mechanism only; it is not an assessment. The athlete is instructed to visit the medical office for the required assessment and final reporting.
- Injury mechanisms are seeded with editable defaults. Administrators can add, rename, deactivate and reactivate options; historical injury records retain their original mechanism text.
- The concussion page is a referral link and QR code for `https://www.concusio.co.za`; no return-to-play interface is provided.

## Team performance and norms

- Team beep score is the mean of each athlete's latest available beep-test result, including imported master-sheet scores, falling back to the athlete's stored beep score when no test result exists.
- Team sport/gym attendance is a log-based estimate: distinct athlete-session presences divided by current roster size multiplied by distinct team session events. Events are grouped by date, session type, sport and session name; only logs classified as training/game or gym contribute. This is not a scheduled-session register, so unlogged events cannot be counted.
- Performance norms are not seeded. Administrators may import verified CSV rows with `test_type, age_min, age_max, gender, sport, rating_label, threshold_value, direction`; blank demographic columns apply to all values for that dimension. Result comparisons appear only when a matching imported norm exists.
- Administrators can preview and import `.xlsx` H-SS master sheets from the Admin page. The importer reads the specified fixed columns, matches existing athletes by `Athlete.id`, user ID, username, email, or exact normalized name tokens, reports row-level errors, imports only valid rows, and uses the workbook hash plus row number to prevent repeat imports. It handles comma-decimal and common thousands-separator strings. If test-date columns are absent, it records the import date and flags that fallback in the preview; a missing term remains unset.
- Master-sheet results are stored as term-based performance tests. Existing typed fields hold the standard metrics; SMM, jump flight times, peak-power readings, and the source beep score are retained in `master_sheet_metrics` and displayed with the athlete's other results. The importer does not create athletes or infer missing results or norms.

## PDF exports and medical privacy

- Athletes can download their own profile PDF; coaches can export profiles for athletes on their teams, and admins can export any athlete profile. These PDFs include profile/sporting-code details and the latest available performance results, but exclude medical notes, injury records, date of birth and other clinical information.
- Coaches can download a team PDF for teams they manage, and admins can export any team report. Team PDFs contain aggregate team statistics only and omit athlete names, identifiers and medical information.
- Injury and concussion records, injury statistics, concussion progress and staff medical profile fields are available to staff only. Athlete injury reports return a receipt ID rather than exposing the clinical record.
- CSV exports remain super-admin-only and are intended for authorized school data administration.

## Tech stack

| Layer    | Stack                                               |
|----------|-----------------------------------------------------|
| Frontend | React 19, Vite, Tailwind CSS, Recharts              |
| Backend  | Flask, SQLAlchemy, Flask-Migrate, JWT (SQLite)      |
| Deploy   | Docker (gunicorn serving API + built frontend)      |

## Local development

### Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
flask --app run.py db upgrade
python run.py                # serves on http://localhost:5000
```

### Frontend

```bash
cd frontend
npm install
npm run dev                  # serves on http://localhost:3000 (proxies /api to :5000)
```

## Production build

```bash
docker build -t her-pace .
docker run -p 8080:8080 her-pace
```

Or manually: `cd frontend && npm run build`, then run the backend - it serves `frontend/dist` automatically.

## Roles

| Role     | Access                                                            |
|----------|-------------------------------------------------------------------|
| Admin    | Everything: users, exports, sports, all students and teams        |
| Coach    | All student profiles, own teams, sessions, results, sports/metrics |
| Student  | Own profile (editable), own sessions and results                  |
