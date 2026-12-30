# passion-creek-events

Keeps the "Coming up" list on the Passion Creek homepage current.

Every morning around 9am Arizona time, `update.py` reads the church's Subsplash calendar and saves it to `events.json`. The homepage reads that file.

- **To add or change an event:** do it in Subsplash. It shows up the next morning.
- **To update right now:** Actions tab, "Update events", "Run workflow".
- **To change the wording on the homepage only:** edit `custom.json`.

`hangouts.json` works the same way for the Hangouts page. It reads the Hangouts calendar in Subsplash. When nothing is scheduled, the list is empty and the page shows its "No hangouts" message.
