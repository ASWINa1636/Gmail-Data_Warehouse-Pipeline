# Ask My Inbox — Retrieval Evaluation Results

- **Run at:** 2026-12-03 05:07 UTC
- **Embedding model:** `sentence-transformers/all-MiniLM-L6-v2`
- **Questions evaluated:** 26
- **Filters:** None (`top_k=5`)

## Vector-only vs Hybrid (Vector + PostgreSQL FTS RRF)

| Mode | Hit@5 | MRR |
|---|---:|---:|
| Vector-only | **0.6923** (18/26) | **0.5750** |
| Vector + FTS (RRF) | **0.6923** (18/26) | **0.5397** |

## Per-Question Results (Vector + FTS (RRF))

| # | Question | Vector Hit@5 | Hybrid Hit@5 | Hybrid RR | Hybrid Rank | Top Retrieved Subject |
|---:|---|---:|---:|---:|---:|---|
| 1 | Which email announces Aaruush Live featuring Ranjit Bajaj? | 1 | 1 | 1.0000 | 1 | Aaruush Live featuring Mr Ranjit Bajaj |
| 2 | Where can students browse past SRMIST IT Insights and IT policies? | 1 | 1 | 1.0000 | 1 | Tech Tip of the Week: Stay Informed. Stay Secure. Follow SRMIST IT Policies |
| 3 | When is the Alumni Talk on Role of Data Science in Industry at SRMIST Vadapalani Campus? | 1 | 1 | 1.0000 | 1 | SRMIST-CET(VDP)-CSE(E-TECH) & DAA organizing an Alumni Talk on " Role of Data Science in Industry" – 16th February 2026 |
| 4 | Which email covers SRMIST performance at the 85th All India Inter-University Athletics Championship? | 1 | 1 | 0.2000 | 5 | Strong minds, quick moves, and united teams create champions-reg |
| 5 | Which email reminds learners about the live problem solving session for Machine Learning for Engineering and Science Applications? | 0 | 0 | 0.0000 | - | Machine Learning for Engineering and Science Applications : Problem solving Session Reminder !! |
| 6 | What is the Kaggle Pokemon Trading Card Game AI Battle Challenge about? | 1 | 1 | 1.0000 | 1 | Competition Launch: The Pokémon Trading Card Game AI Battle Challenge |
| 7 | Which email reminds students to complete remaining week-wise activities for the AICTE-EduSkills Virtual Internship Program? | 1 | 1 | 1.0000 | 1 | Complete your week-wise activities |
| 8 | Where can learners access Week 10 lecture videos for Machine Learning for Engineering and Science Applications? | 1 | 1 | 0.2500 | 4 | Machine Learning for Engineering and science applications - Week 5 Content & Assignment is live now !! |
| 9 | Where can candidates download the hall ticket for the NPTEL March 2026 exams? | 0 | 0 | 0.0000 | - | March 2026 NPTEL Exams - Hall Tickets Released! |
| 10 | When is the deadline for Assignment 10 in Machine Learning for Engineering and Science Applications? | 0 | 0 | 0.0000 | - | Machine Learning for Engineering and science applications : Assignment 9 Solutions Released!! |
| 11 | Which NPTEL newsletter mentions IITM EVEND cohort 3 program? | 0 | 0 | 0.0000 | - | NPTEL Newsletter: Study at IIT Madras - Data Science, Management, Aeronautics, ELectronics - Anyone/Anywhere, JEE not required! |
| 12 | Which email notifies about Technical Assessment 3 on Learnsquare? | 0 | 0 | 0.0000 | - | Week 3 Feedback Form:Machine Learning for Engineering and science applications!! |
| 13 | When does the Internshala webinar go live in June? | 0 | 1 | 0.5000 | 2 | ZS ASSOCIATES CAMPUS BEATS - COMPANY REGISTRATION RQD |
| 14 | What time is the ZS Campus Beats Webinar on Superset? | 1 | 0 | 0.0000 | - | ZS ASSOCIATES CAMPUS BEATS - COMPANY REGISTRATION RQD |
| 15 | When was the first technical session for the IBM SkillsBuild 6-Week Internship Program? | 0 | 0 | 0.0000 | - | Welcome to the IBM SkillsBuild 6-Week Internship Program \| Orientation on 14th Nov |
| 16 | What coupon code gives an extra 10 percent discount on Internshala Training courses? | 1 | 1 | 1.0000 | 1 | Exclusive Benefit For You As Part Of Internshala's Association With Your College |
| 17 | Which email announces the IBM Industry Training and Stipend Based Internship Program? | 1 | 1 | 1.0000 | 1 | IBM Industry Training and Stipend Based Internship Program - Application Open |
| 18 | Which email mentions the Wipro-Aligned Stipend-Based Internship and Placement Readiness Program 2026? | 1 | 1 | 1.0000 | 1 | Wipro–Aligned Stipend-Based Internship & Placement Readiness Program 2026 \| SRM University |
| 19 | Which email is about being chosen for the TechMCODE hackathon from Tech Mahindra? | 1 | 1 | 0.3333 | 3 | TECH MAHINDRA - TechMCODE Round 2 shortlist for online test 06.06.2026 |
| 20 | Which placement email confirms an application for Analyst Data Scientist at Tredence? | 1 | 1 | 1.0000 | 1 | Successfully applied for Analyst-Data Scientist at TREDENCE |
| 21 | Which placement notice gives instructions for the EY GDS PPT process on 05 August 2026? | 1 | 1 | 1.0000 | 1 | EY GDS - PPT PROCESS \| 05 AUGUST 2026 \| IMPORTANT INTSRUCTIONS |
| 22 | Which placement email asks students to fill a mandatory Google form for Euler Motors role preference? | 1 | 1 | 0.5000 | 2 | Euler Motors / Role Preference (Core) / Mandatory Google form |
| 23 | What does the TCS placement notice say about accessing and completing the application form before July 15? | 1 | 1 | 0.2500 | 4 | TCS - INTERVIEW SCHEDULE(15,16,17 - JULY) |
| 24 | What is the TVS Credit E.P.I.C. 8.0 campus challenge programme? | 1 | 1 | 1.0000 | 1 | TVS Credit E.P.I.C. 8.0 |
| 25 | When is the Tata Power interview process scheduled? | 1 | 1 | 1.0000 | 1 | TATA POWER INTERVIEW PROCESS - 26-05-2026 |
| 26 | When is the last session of the IBM SkillsBuild-AICTE Internship with Edunet Foundation? | 0 | 0 | 0.0000 | - | Welcome to the IBM SkillsBuild 6-Week Internship Program \| Orientation on 14th Nov |
