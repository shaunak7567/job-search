# JobHunt 3000

A job search command center that runs as two static pages, with nothing to build or install:

- **`index.html`**: the desktop app
- **`mobile.html`**: the phone app, with a bottom tab bar
- **`manifest.json`**: lets you add the mobile page to your home screen
- **`data/cyber-startups.json`** and **`data/cyber-startup-jobs.json`**: the Cyber Startups list and their open jobs, refreshed every 4 days by **`scripts/update_cyber_startups.py`** through a GitHub Actions workflow

Sign-in and data sync use Supabase, so your pipeline, tasks and settings follow you between desktop and mobile. The AI features call the Claude API directly from your browser with your own API key.

**Live URLs** (GitHub Pages):

- Desktop: `https://<username>.github.io/job-search/`
- Mobile: `https://<username>.github.io/job-search/mobile.html`

---

## Features

### Plan and track

| Feature | Desktop | Mobile | What it does |
|---|:-:|:-:|---|
| Dashboard / Home | ✅ | ✅ | Stats, week progress, follow-up alerts, recent applications |
| 30-Day Battle Plan | ✅ | ✅ | Four-week checklist with progress bars, synced across devices |
| Application Pipeline | ✅ | ✅ | Six-stage Kanban and list view, match badges; interview log and CSV export on desktop |
| Follow-Up Alerts | ✅ | ✅ | Overdue items in red, due soon in orange, with a badge count |
| Emergency Checklist | ✅ | | First steps right after losing a job |
| Skills Tracker | ✅ | | Track the skills you're picking up |
| Hiring Funnel Guide | ✅ | | How each hiring stage works and how to get through it |

### Find jobs and people

| Feature | Desktop | Mobile | What it does |
|---|:-:|:-:|---|
| Find Jobs | ✅ | ✅ | Live search across LinkedIn, Indeed, Glassdoor and more (JSearch, plus Adzuna if you add a key), with filters, saved searches and caching |
| Match Score | ✅ | ✅ | Match % on every job card, with skills, gaps and a positioning tip |
| Contact Finder | ✅ | ✅ | Finds recruiters and hiring managers using Hunter.io and Claude web search |
| My Network | ✅ | ✅ | Import your LinkedIn connections CSV to see who you know at each company |
| Daily Digest | ✅ | ✅ | Emails you new jobs from your saved searches every morning, scored and ranked (needs the Supabase Edge Function) |
| **🚀 Cyber Startups** | ✅ | ✅ | Recently funded cybersecurity startups and their open jobs, refreshed every 4 days (see below) |
| RSAC 2026 Exhibitors | ✅ | | Searchable list of RSAC 2026 exhibitors |

### AI tools (needs a Claude API key)

| Feature | Desktop | Mobile | What it does |
|---|:-:|:-:|---|
| AI Package | ✅ | ✅ | When you apply: match score, tailored ATS resume, cover letter, and recruiter and hiring-manager messages |
| AI Tools | ✅ | ✅ | Run the resume, cover letter and outreach generators on their own; upload your LinkedIn PDF and base resume |
| Research Bot | ✅ | ✅ | Floating chat with live web search for company culture, news, salary and interview process |

### Settings

| Feature | Desktop | Mobile | What it does |
|---|:-:|:-:|---|
| **🔑 API Keys** | Sidebar → Settings, or the 👤 menu | 👤 menu, or AI tab → "Manage all API keys" | Add, change or clear every service key in one place, and move them between devices with a setup code |

### Interview prep

| Feature | Desktop | Mobile | What it does |
|---|:-:|:-:|---|
| **🎓 Interview Prep Hub** | Sidebar → AI Assistant | AI tab → "Open Interview Prep" | Code explainer and interview coach, described below |
| **💻 LeetCode by Company** | Sidebar → Tools | **Prep** tab | LeetCode questions each company asks, described below |

**🎓 Interview Prep Hub** (code explainer, needs a Claude API key) has five tabs:

1. **Explain Solution**: paste your solution to get the pattern, pseudocode first, a line-by-line walkthrough and the complexity. There are also buttons for complexity only, gotchas and edge cases, and a revision card.
2. **Visualize / Trace**: paste code with a sample input to step through it line by line. It shows arrays, pointers, hash maps, linked lists, trees, stacks, queues, graphs and changing variables, with play, pause and speed controls.
3. **Ask Doubt**: a chat for coding interview questions such as concepts, debugging and other ways to solve a problem.
4. **Company Prep**: a prep plan for a specific company, role, interview type and number of days.
5. **System Design**: pick a topic, or type your own, to get a structured design walkthrough.

**🚀 Cyber Startups** lists cybersecurity startups that recently raised money, and so are likely hiring. On desktop it's in the sidebar under Job Discovery; on mobile it's at the top of the Find tab or in the 👤 menu.

- The data comes from two public trackers, [New Market Pitch](https://newmarketpitch.com/blogs/news/cybersecurity-list-deals) and [Funded Startups Daily](https://www.fundedstartupsdaily.com/raises/cybersecurity/), merged into one row per company with its latest round. The page shows when the list was last updated.
- Filter by time window (30 days to all time), stage, focus area (AI security, identity, cloud and so on), country and **hiring only**. Search by company, investor or founder, and sort by newest, biggest raise or name.
- Each startup has **🔍 Find jobs**, which runs the portal's own job search for that company, plus links to LinkedIn jobs, its careers page, the company website and the funding news.
- **💼 Openings** (the second tab) lists the open jobs at these startups, read directly from their job boards (Greenhouse, Ashby, Lever, Workable). Filter by role type (senior and leadership, AI and ML, engineering, security and research, product, go-to-market), **location** (🇺🇸 United States, 🇮🇳 India, either, or other countries), posting date, company and **remote only**, or search by title, team or location. **Apply & track** opens the posting and adds it to your pipeline as "applied". A startup's **💼 N openings** badge jumps straight to its jobs.
- The country comes from each job's location and the job board's own country fields. A job open in several countries ("US or Canada") counts for each; a bare "Remote" with no country only shows under All locations.
- Not every startup is covered: some don't use one of those job boards, and some boards can't be matched safely. Each match is verified (see `scripts/startup_jobs.py`) so you don't get jobs from a different company with a similar name, such as "Zip" instead of "Zip Security".

**How the refresh works:** [`scripts/update_cyber_startups.py`](scripts/update_cyber_startups.py) reads both sources and writes [`data/cyber-startups.json`](data/cyber-startups.json), then [`scripts/startup_jobs.py`](scripts/startup_jobs.py) collects the openings into [`data/cyber-startup-jobs.json`](data/cyber-startup-jobs.json). Job boards it has already found are re-read every run; startups without one are re-checked every 4 weeks. The GitHub Actions workflow [`update-cyber-startups.yml`](.github/workflows/update-cyber-startups.yml) runs it on days 1, 5, 9, … 29 of each month (every 4 days; GitHub's scheduler can't count days across months) and commits the new file. If a source can't be read, that source's entries from the previous run are kept. To refresh by hand, open the repo's **Actions** tab → *Update cybersecurity startups* → **Run workflow**, or run `python3 scripts/update_cyber_startups.py` locally. GitHub pauses scheduled workflows in repos with no activity for 60 days; re-enable it from the Actions tab if that happens.

**💻 LeetCode by Company** loads question lists from [liquidslr/leetcode-company-wise-problems](https://github.com/liquidslr/leetcode-company-wise-problems), which covers 470+ companies and is built from LeetCode's company tags. It doesn't need an API key.

- Search for a company. Suggestions come from the repo's company list, which is cached for a week.
- Filter by time window (last 30 days, 3 months, 6 months, older than 6 months, all time) and by difficulty.
- Each problem shows its difficulty, a frequency bar and its topics, and links to LeetCode.
- Companies already in your pipeline appear as one-click shortcuts.
- The data loads live from GitHub, so this feature needs an internet connection.

---

## Setup

### Accounts

| Service | Needed for | Required? | Free tier |
|---|---|---|---|
| [GitHub](https://github.com) | Hosting with GitHub Pages | Yes | Free |
| [Supabase](https://supabase.com) | Sign-in, data sync, Daily Digest schedule | Yes | Free |
| [Anthropic](https://console.anthropic.com) | All AI features, including the Interview Prep Hub | Optional | Pay per use |
| [RapidAPI, JSearch](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch) | Find Jobs | Optional | 200 searches/month |
| [Adzuna](https://developer.adzuna.com) | Extra job coverage in Find Jobs | Optional | 1,000 searches/month |
| [Hunter.io](https://hunter.io) | Contact Finder emails | Optional | 25 searches/month |
| [Resend](https://resend.com) | Sending the Daily Digest email | Optional | 3,000 emails/month |

### 1. Supabase

1. Create a project at supabase.com.
2. In **SQL Editor**, run:

   ```sql
   CREATE TABLE user_data (
     id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
     user_id uuid REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL UNIQUE,
     data jsonb DEFAULT '{}'::jsonb,
     updated_at timestamptz DEFAULT now()
   );
   ALTER TABLE user_data ENABLE ROW LEVEL SECURITY;
   CREATE POLICY "read"   ON user_data FOR SELECT USING (auth.uid() = user_id);
   CREATE POLICY "insert" ON user_data FOR INSERT WITH CHECK (auth.uid() = user_id);
   CREATE POLICY "update" ON user_data FOR UPDATE USING (auth.uid() = user_id);
   ```

3. In **Project Settings → API**, copy the Project URL and the **anon** key. Never use the `service_role` key in these pages.
4. Set `SUPABASE_URL` and `SUPABASE_ANON_KEY` near the top of the main script in **both** `index.html` and `mobile.html`.
5. In **Authentication → URL Configuration**, add your desktop and mobile URLs.

### 2. GitHub Pages

In **Settings → Pages**, publish from the `main` branch, `/ (root)` folder. The site goes live about a minute later.

### 3. API keys

Open **🔑 API Keys**: on desktop it's under Settings in the sidebar or in the 👤 menu; on mobile it's in the 👤 menu or at the top of the AI tab. It has one card per service:

| Service | Used by |
|---|---|
| Claude (Anthropic) | AI Package, AI Tools, Match Score, Research Bot, Contact Finder search, Interview Prep Hub |
| RapidAPI, JSearch | Find Jobs, RSAC exhibitor job lookups |
| Adzuna (App ID and App key) | Extra job coverage in Find Jobs |
| Hunter.io | Contact Finder emails |

Each card shows whether a key is saved (with its last 4 characters), and lets you save, replace or clear it, with a link to where you get one. The older key boxes in Find Jobs and AI Tools still work and stay in step with this page.

Keys are saved **only in that browser**, not in your synced account or this repo, so each device needs its own copy. To copy them to your phone:

1. On desktop, open 🔑 API Keys and click **Copy setup code**.
2. Send the code to yourself, for example in a note to self. It contains your actual keys, so don't share it.
3. On your phone, open 🔑 API Keys, paste the code and tap **Import**. Then delete the note.

### 4. Daily Digest (optional)

The digest runs as a Supabase Edge Function called `daily-job-digest`. That function isn't in this repo; it's kept with the setup files. Deploy it with the Supabase CLI, set its secrets (RapidAPI, Anthropic, Resend), and turn on the digest in the app's AI section. The in-app setup box walks through the exact commands.

---

## Making changes

Both pages are single, self-contained HTML files. Edit them, commit, and push to `main`, and GitHub Pages redeploys on its own.

When you edit on github.com, always start from the latest version in the repo. Uploading an older local copy overwrites newer work. That happened on Nov 30, 2026, when the Interview Prep Hub was lost and had to be restored.
