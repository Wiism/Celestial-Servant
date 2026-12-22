import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main() -> None:
    token = os.environ.get("DISCORD_BOT_TOKEN")
    channel_id = os.environ.get("DISCORD_CHANNEL_ID")

    if not token:
        raise SystemExit("Set DISCORD_BOT_TOKEN before running this script.")
    if not channel_id or not channel_id.isdecimal():
        raise SystemExit("Set DISCORD_CHANNEL_ID to a text channel's numeric ID.")

    message = os.environ.get("DISCORD_TEST_MESSAGE", "Hello from my Discord bot!")
    request = Request(
        f"https://discord.com/api/v10/channels/{channel_id}/messages",
        data=json.dumps({"content": message}).encode("utf-8"),
        headers={
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (https://discord.com, v10)",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise SystemExit(f"Discord returned HTTP {error.code}: {details}") from error
    except URLError as error:
        raise SystemExit(f"Could not connect to Discord: {error.reason}") from error

    print(f"Message sent. Discord message ID: {result['id']}")


if __name__ == "__main__":
    main()
