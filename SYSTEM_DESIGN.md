# Weather Guy design

Venomsec45

Portfolio project

## 1. Overview

Most people view the weather through a website or an app regardless of the device that the user uses. Despite the great experience, many of users get distracted on ads which ruins UX, some weather websites require user account, some weather websites have bad UI which can cause difficulties on a user to read or view weather information, and the information shown in the weather website is inaccurate.

Weather Guy is a website that shows weather information to the user based on location without any interruptions. This website lets user view weather information, search a city under a country, customize, and add a city or a country as favorite. Ads will be eliminated before production to avoid destroying UX. An AI tool will be used to create the backend code, frontend, and UI to speed up tasks and automate repetitive tasks then the source code of the backend will be deeply analyzed, tested using several tools, and reviewed before the launch. Also, Docker will be used to run the website without installing additional dependencies or doing manual configurations so that the website can be run in any environment regardless of their OS.

| Field | Your answer |
| --- | --- |
| Project name | WeatherGuy |
| One-sentence purpose | A weather website that lets users view weather information based on user’s location. |
| Target users | Regular people |
| Roles | Ordinary user and admin |
| Top 4 things users do | View weather information, search a location to view their weather information, sign up, and log in |
| In scope | Website (Responsive) |
| Out of scope (not building now) | Mobile app |
| Owner and date | Shaun (Date unknown) |

## 2. Requirements

**In plain words:** functional = *what* it does (verbs). Non-functional = *how well* it does it.

**Functional (what it does)**

- Users can sign up, log in, log out
- Users can view the weather information
- Users can search a location to see its weather information
- Allows the website to send notifications to the user
- Users can customize based on user’s preferences
- Users can view the website

**Non-functional (how well)**

- The website will show weather information with the average time of 2 seconds
- 99.9% uptime allows about 8.8 hours of downtime a year
- Passwords hashed using bcrypt with salting, all traffic over HTTPS
- Daily backup, restore tested monthly, letting the user agree to our terms and policy
- Log in time is estimated in 0.5 to 1.5 seconds
- It will take an average of 1 to 2 minutes of account creation depending on the environment

## 3. Estimated scale estimates

The following below are the estimated number of each activity such as requests, registering users, and reads and writes. This is not the actual scale.

| Category | Estimated number |
| --- | --- |
| Registered users | \[10,000\] |
| Daily active users (DAU) | \[1,000\] |
| Requests per user per day | \[100\] |
| Average requests per second | \[0.6\] |
| Peak requests per second | \[12\] |
| Reads vs writes | \[50 : 24\] |
| Storage after 1 year | \[3GB\] |

## 4. Architecture

The following below shows the architectural design of our backend. Also, it shows what programming language, database, and tools are used to server with a purpose.

*Diagram: Everything runs in one FastAPI process (architecture · 7 parts, 1 request path)*

Programming languages and tools to use

| Part | Your choice | Reason |
| --- | --- | --- |
| Language and framework | Python ( FastAPI) | For efficiency, fast debugging, speed, flexibility |
| Database | Postgresql | Will be used as a production database |
| Cache | Redis | Rate pimiting, prevent brute force, show frequently searched countries or cities without database lookup |
| Queue and workers | None — FastAPI BackgroundTasks | One dev, low traffic — background tasks (email, cleanup) run inside the same process using FastAPI BackgroundTasks. Add a queue later if jobs take too long or need retries. |
| Server | Ubuntu vps | A vps from oracle always free plan used to host the website without additional charges |

## 5. API design

The following below shows the API endpoints and what each API endpoint does to a user. Also, it shows the success and common errors that can occur. It shows the purpose of each API endpoint.

| Method | Category | Path | What it does | Success | Common errors |
| --- | --- | --- | --- | --- | --- |
| GET | Authentication | /v1/auth/login | Info response describing how to log in (no HTML form, backend-only) | 200 | — |
| POST | Authentication | /v1/auth/login | The user enters email and password to log in | 200 | 422, 401, 429 |
| POST | Authentication | /v1/auth/logout | Ends the current session | 200 | 401 |
| GET | Authentication | /v1/auth/signup | Info response describing how to sign up (no HTML form, backend-only) | 200 | — |
| POST | Authentication | /v1/auth/signup | User enters email and password for account creation | 201 | 422, 409 |
| GET | Authentication | /v1/auth/password-reset | Info response describing the reset flow (no HTML form, backend-only) | 200 | — |
| POST | Authentication | /v1/auth/password-reset | User enters email, an OTP is emailed if the account exists | 200 | 422, 429 |
| GET | Authentication | /v1/auth/otp | Info response describing the OTP step (no HTML form, backend-only) | 200 | — |
| POST | Authentication | /v1/auth/otp | User submits the OTP from their email | 200 | 400, 429 |
| GET | Authentication | /v1/auth/password-confirm | Info response describing the new-password step (no HTML form, backend-only) | 200 | — |
| POST | Authentication | /v1/auth/password-confirm | New password + confirm password submitted; requires a verified OTP first | 200 | 400, 422 |
| GET | Weather | /v1/weather | Weather information for a city or lat/lon query (country, city, temperature) | 200 | 400 |
| GET | Weather | /v1/weather/search/{city} | Search a city's weather | 200 | 400 |
| GET | Weather | /v1/weather/favorites | List the logged-in user's favorite cities | 200 | 401 |
| POST | Weather | /v1/weather/favorites | Add a country/city as a favorite | 201 | 401, 422 |
| GET | Admin | /v1/health | Server health check, admin role only | 200 | 401, 403, 503 |

**Fixes applied to this table (from the earlier draft):** removed URL-encoded spaces (`%20`) from paths — real endpoints don't contain literal spaces; split the old `/weather/v1/...` paths into a consistent `/v1/weather/...` prefix matching the auth routes; split the old GET-only "add favorite" into a proper `GET` (list) + `POST` (add) pair, since adding data must never be a `GET`; added the `POST /v1/auth/logout` and `GET /v1/health` endpoints, which were required by sections 2 and 11 but missing from this table; the four `GET .../login`, `.../signup`, `.../password-reset`, `.../otp` "page" endpoints return a small JSON hint instead of an HTML form, since this project is backend-only (no frontend/UI).

## 6. Data model

The following below shows the structure of the Postgresql database. It shows the tables with their columns from a table and shows the columns that is conected to a column from a different table. The tables are organized and normalized to prevent redundancies or unorganized data.

| Table | Columns | Rules |
| --- | --- | --- |
| users | id, email, password\_hash, role, created\_at | email is unique and not null, password\_hash is not null, role is one of 'user' or 'admin' (default 'user') |
| favorites | id, user\_id, city\_id | user\_id is a foreign key to users(id), city\_id is a foreign key to city(id) |
| countries | id, name | name is unique and not null |
| city | id, country\_id, name | country\_id is a foreign key to countries(id), name is not null |

## 7. Authentication, Authorization, and security

In our website, the importance of authentication, authorization, and security are a priority as they help reduce risks that can give a negative impact to the website. Authentication is what role is allowed to access the system. Authorization is what someone with a role can do to the system. Security is protecting the website from attacks.

| Question | Answer |
| --- | --- |
| How do users log in? | Email and password |
| How is a login remembered? | Session cookie (HttpOnly, Secure) or short-lived token |
| What roles exist? | user and a role with a higher privilege |
| What can users do? | View weather information, search a country or a city, customize UI, and receive notifications |
| What users cannot do? | Remove or add a country, gain access to the database, change session token to access other’s accounts, and access pages that requires higher privilege |
| What someone with a higher privilege or admins do? | Manage the database, modify or delete users, gain access to the vps (if authorized or if a developer), add a country, and view the source code (for developers only) |
| What will happen if someone is attempting to access someone’s account by brute forcing? | Account lockout will occur in about 10 minutes. |
| If a vulnerability is found in the website, what will happen? | Quickly fix the vulnerability and apply a patch.&#32; |
| If multiple attacks occur, what should you do? | Temporarily make the website inactive if necessary. Check logs, metrics, and request flow. Check what went wrong in the vps. Monitor logs in uvicorn, implement strictier security measures, perform a network and website scan to find attack vectors. Block the same IP address. Implement IPS to prevent attacks if not yet implemented |
| How are passwords stored? | Hashed with bcrypt. Never stored or logged in plain text. |
| How do you prevent SQL injection? | Parameterized queries via mysql.connector. User input is never concatenated into SQL strings. |
| What happens when a session or token expires? | The user is redirected to the login page. Expired tokens return 401 Unauthorized. |
| How do you protect the API from abuse? | Rate limiting with Redis, applied per IP and per user. Exceeding the limit returns 429 Too Many Requests. |
| What sensitive data must never appear in logs or error responses? | Passwords, tokens, OTP codes, session IDs, and personal user data such as email addresses. |
| How is the connection between client and server secured? | HTTPS (TLS) for all traffic. HSTS header is enabled to prevent protocol downgrade attacks. |

## 8. Caching and performance

**In plain words:** a cache is the counter of ready-made dishes: repeat orders skip the kitchen. Measure first, then fix the slowest thing. Do not guess.

| What to cache | How long (TTL) | When it goes stale |
| --- | --- | --- |
| Login timeout | 6 minutes | After the expiration ends |
| OTP | 4 minutes | After the expiration ends or if the user entered the OTP. |
| Commonly searched countries | 3 days | When the user did not search on the commonly searched countries within 3 days. |

## 9. Background jobs and async work

| Job | Triggered by | Runs | If it fails |
| --- | --- | --- | --- |
| Password reset request | Clicking a  “Forget password” button. | Sends a password reset email with a one-time OTP code (matches the `/v1/auth/otp` step instead of a separate token link) | Log error, show user “If this email exists, we sent a reset code”, retry sending once |
| Health check | Automatic (not accessible by anyone except roles with higher privileges) | Emails a developer or an admin automatically about ongoing activities in the server | Check logs, docker logs, configure the environment if necessary, check the platform where the vps was established. |

## 10. Reliability and error handling

| What breaks | What the user sees | What the system does |
| --- | --- | --- |
| Database is down | “Sorry, we’re having trouble. Try again in a minute.” | Alert on-call, health check returns 503, retry DB connection every 10 seconds |
| Another service is slow | Show cached weather data with a “last updated” timestamp | Timeout after 5 seconds, retry once, circuit breaker stops calls for 60 seconds if the API keeps failing |
| Bad input | “Please enter a valid city name” or “Latitude must be between -90 and 90” | Reject with 400, log the field name not the value, never log tokens |
| Server crashes | Users see no downtime if a second server takes over | Process manager (gunicorn/systemd) restarts the worker automatically |

## 11. Observability: logs, metrics, alerts

The following below are the tools that I will use to check logs, monitor performance or website activity, trace request flow, and conduct a health check.

| Signal | What to record | Your setup |
| --- | --- | --- |
| Logs | Request, response, and error logs | Uvicorn |
| Metrics | Rate (requests/sec), Errors (% failing), Duration (how slow) | Prometheus |
| Alerts | When database is down or an internal problem occurs in the uvicorn API. | smtplib and other email libraries (automaticaly sends an email in case of server error) |
| Health check | Server’s health | <https://your-domain.com/v1/health> (only accessible to roles with higher privileges) |
| Tracing | Request flow | Jaeger |

## 12. Deployment and environments

The following below are the stages of development split into three environments: local, staging, and production. Each stage will show the process of website development and how the system will be developed.

| Environment | Purpose | Data | Who can deploy |
| --- | --- | --- | --- |
| Local | Create the backend code with the help of AI, design the database, setup, configuration, and test API | Fake data | Me |
| Staging | Creating the backend with frontend and UI. Putting sensitive credentials or files in an .env file and .dockerignore, testing API, simulating attacks, testing business logic, using tools to expose leaks before production, adding firewalls, implementing least privilege, proxy server use, implementing load balancers, and implementing a backup load balancer if any load balancer failed. Examine UI and the flaws. | Fake or anonymized data | Me |
| Production | Run the website using ubuntu VPS from Oracle. Release the website to the public. Check logs, metrics, and requests flow. | Real data | Me |

## 13. Risks, trade-offs, open questions

**Decisions and trade-offs**

These are the chosen tools over a decision that will serve the benefit most. It also shows why that tool was chosen on the website development.

| Decision | We chose | Instead of | Why |
| --- | --- | --- | --- |
| Database | PostgreSQL | MongoDB or another NoSQL store | Weather and user data is structured and relational, free managed PostgreSQL tiers available |
| Programming language | Python | Javascript or PHP | Flexibility, faster to debug, syntax, offers multiple libraries |
| Architecture | Monolith (one app) | Microservices | One developer, one codebase is simpler to deploy, debug, and maintain |
| Server | Oracle | AWS or Azure | Free forever and no paid charges (Weather website is suitable on free IAAS). |
| Domain registrar | Duck DNS | Hostinger | Free hosting and DNS service. No plan or no unexpected charges. |

**Risks**

Risks are important to know as they negatively impact the website. Even if the risk is low, it is important to know how to manage, control, or mitigate these risks especially high risks. Also, a plan is shown on how I manage or control the risks

| Risk | Likelihood (low, medium, high, critical) | Impact (low, medium, high, critical) | Plan |
| --- | --- | --- | --- |
| Free weather API rate limit hit | Medium | High | Cache responses for 30 minutes, show cached data when limit is reached. Show current data. |
| VPS provider is down | Low | High | Use the developer’s laptop to host the website. Other platforms such as AWS (if permitted), netlify, or vercel can be used as a backup. |
| Data loss (database crash) | Low | Critical | Daily automated backup (pg\_dump), tested restore procedure. Test backup before implementing it to the database. |
| Internal server error | Medium | High | Quickly check API logs, identify what caused the problem, debug backend code if necessary, inspect the database to see any problems. Send an email to every user account so that they will be informed that the website will undergone maintenance. |
| Leaked API key | Medium | Critical | Revoke and replace the old API key immediately. Find the exposure vector before applying fixes. Put API keys (new) in an .env file and put the .env file in .gitignore and .dockerignore. Check usage and billing logs. Audit created resources and permissions. rotate secondary secrets. Use a history-rewriting tool like [**git-filter-repo**](https://github.com/newren/git-filter-repo) or [**BFG Repo-Cleaner**](https://rtyley.github.io/bfg-repo-cleaner/) to scrub the secret from past commits. Configure billing and usage caps in paid API services. |
| Pop up ads | Low | Medium | Remove ads or restrict the domain from gaining ads. Conduct a network configuration in the vps if possible. |
