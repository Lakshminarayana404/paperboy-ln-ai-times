# LinkedIn post draft

Remember the paperboy? 🗞️

Growing up in Tirupati, the newspaper landed at our door every morning. My father read the front page first, then sports, then the local Tirupati pages tucked inside.

Today nobody has time for a paper, and nobody delivers one. But we still want to know what's new in our field, what's happening in AI, and, for many of us on visas, what changed in immigration this week.

So I built **Paperboy LN AI Times**, a personal AI newspaper. 👇

✍️ You tell it who you are: your role, experience, tech stack, the "pages" you want, your favourite sport.
🤖 Every morning an AI editor reads the news, picks the stories that matter to *you*, and writes short, simple summaries, each linked to the original source.
📬 It lands in your inbox at your time, laid out like a real newspaper: *The [Your Name] Times*.

A data engineer gets "Data Engineer Today", AI Innovation, Immigration Watch and her cricket page. An AI engineer gets a completely different paper.

Under the hood (for the engineers):
• Python job on GitHub Actions, run hourly so every reader gets their paper at their local time
• Google Gemini as the "editor", grounded so it can only pick from real fetched stories; no invented news
• Supabase with row-level security (the website can only add sign-ups, never read them)
• Double opt-in, one-click unsubscribe, "news only, not advice" notes on immigration and health
• Built entirely on free tiers

Try it (free): [link to site]
Code (open source): [link to GitHub]

What page would you add to your paper? 👇

#AI #GenerativeAI #AIEngineering #Python #OpenSource #SideProject
