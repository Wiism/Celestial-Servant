"""Views of one immutable scan. Pages never mix two scans."""

import discord


def when(t):
    return discord.utils.format_dt(t, style="R") if t else "No observation yet"


def header(r, title):
    scan = f"Scanned {discord.utils.format_dt(r.scanned, 'f')} ({when(r.scanned)})"
    if r.ages() > 1800:
        scan += "\n⚠ Older than 30 minutes. Status may have changed."
    return discord.Embed(
        title=f"{r.name}  ·  {title}", description=scan, color=0x6089E8
    )


def status(m):
    return {True: "🟢 Online", False: "⚫ Offline", None: "⚪ Unknown"}[m.online]


def profile(r, m):
    e = header(r, m.name)
    for name, value in [
        ("At scan", status(m)),
        ("Level", m.level or "?"),
        ("Class", m.job),
        ("Rank", m.rank),
        (
            "Last seen online",
            f"{discord.utils.format_dt(m.seen, 'f')} ({when(m.seen)})"
            if m.seen
            else when(None),
        ),
    ]:
        e.add_field(name=name, value=value)
    e.set_footer(
        text="Last seen is the most recent scan that saw this character online."
    )
    return e


def stats(r):
    e = header(r, "Guild overview")
    offline = sum(m.online is False for m in r.members)
    e.add_field(
        name=f"{len(r.members)} members",
        value=f"{r.online} online  ·  {offline} offline  ·  {len(r.members) - r.online - offline} unknown",
        inline=False,
    )
    levels = [m.level for m in r.members if m.level]
    if levels:
        e.add_field(
            name="Levels",
            value=f"{min(levels)} to {max(levels)}  ·  Average {sum(levels) / len(levels):.1f}",
            inline=False,
        )
    for field, title in [("job", "Classes"), ("rank", "Ranks")]:
        lines = [f"{name} **{count}**" for name, count in r.counts(field)]
        value = ""
        for line in lines:
            if len(value) + len(line) > 1020:
                value += "…"
                break
            value += line + "\n"
        e.add_field(name=title, value=value)
    e.set_footer(
        text=f"{len(r.select('unseen'))} members have no online observation yet."
    )
    return e


def listing(r, mode, **filters):
    chosen = r.select(mode, **filters)
    title = {
        "roster": "Roster",
        "online": "Online at scan",
        "unseen": "Never seen online",
        "inactive": f"Last seen at least {filters.get('days', 7)} days before scan",
    }[mode]
    note = {
        "unseen": "These members have no online observation. Inactivity is unknown.",
        "inactive": f"Only confirmed offline members with a known last sighting. {len(r.select('unseen'))} unseen excluded.",
    }.get(mode, "")
    pages = []
    for start in range(0, max(1, len(chosen)), 10):
        e = header(r, f"{title}  ·  {len(chosen)}")
        lines = []
        for m in chosen[start : start + 10]:
            line = f"{status(m).split()[0]} **{m.name}**  ·  Lv {m.level or '?'}  ·  {m.job}  ·  {m.rank}"
            if m.online is not True and mode != "unseen":
                line += "  ·  " + (f"Seen {when(m.seen)}" if m.seen else "Unseen")
            lines.append(line)
        e.description += "\n\n" + ("\n".join(lines) or "No matching members.")
        e.set_footer(
            text=f"Page {start // 10 + 1} of {max(1, (len(chosen) + 9) // 10)}  ·  "
            + (note or "🟢 Online   ⚫ Offline   ⚪ Unknown   ·   At scan time")
        )
        pages.append(e)
    return pages


class Pages(discord.ui.View):
    def __init__(self, pages):
        super().__init__(timeout=180)
        self.pages = pages
        self.index = 0
        self.refresh()

    def refresh(self):
        self.previous.disabled = self.index == 0
        self.next.disabled = self.index == len(self.pages) - 1

    async def move(self, i, step):
        self.index = max(0, min(self.index + step, len(self.pages) - 1))
        self.refresh()
        await i.response.edit_message(embed=self.pages[self.index], view=self)

    @discord.ui.button(label="Previous", style=discord.ButtonStyle.secondary)
    async def previous(self, i, button):
        await self.move(i, -1)

    @discord.ui.button(label="Next", style=discord.ButtonStyle.primary)
    async def next(self, i, button):
        await self.move(i, 1)


async def show(i, pages):
    if len(pages) == 1:
        await i.response.send_message(embed=pages[0], ephemeral=True)
    else:
        await i.response.send_message(embed=pages[0], view=Pages(pages), ephemeral=True)
