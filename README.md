# X Bookmark Search

Turn your X bookmarks into a searchable personal library. Find saved posts by keyword or meaning, and browse them as cards.

[日本語 README](README.ja.md)

![Demo: browsing and searching fictional bookmarks](assets/demo.gif)

[Watch the demo video](assets/demo.mp4) · [View screenshot](assets/demo.png)

## What it does

- Sync bookmarks through the official X API into a local SQLite database.
- Search by keyword, semantic similarity, or a combination of both.
- Browse posts with images and available X Article content, newest first.
- Translate supported posts into Japanese using OpenAI.
- Try a fictional sample library with **Demo mode**: no API keys needed.

## Try the demo

You need Python 3.11 or newer. Download or clone this repository, then:

**Windows:** Install Python and the Python Launcher, then double-click `start-windows.bat`.

**macOS:** Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run `./run.sh` in the project folder.

The app opens in your browser. Enable **Demo mode** in the sidebar to browse fictional posts and try keyword search. Demo mode does not make API calls or change your saved bookmarks. AI search and actual synchronization require setup below. The interface supports Japanese and English; existing automatic translations are into Japanese.

## Connect your bookmarks

1. Create an app in the [X Developer Console](https://console.x.com/), with access to the bookmarks endpoint. Configure OAuth 2.0 with `bookmark.read`, `tweet.read`, `users.read`, and `offline.access` scopes.
2. Obtain a user access token and refresh token using an OAuth 2.0 authorization flow. This project does not yet include an OAuth sign-in flow; tokens must be obtained separately.
3. Copy `.env.example` to `.env` (the Windows launcher creates it on first run). Fill in `X_CLIENT_ID`, `X_USER_ACCESS_TOKEN`, `X_REFRESH_TOKEN`, and, if your app is a confidential client, `X_CLIENT_SECRET`.
4. Restart the app, turn off Demo mode, and select **Sync from X**.

For AI search and Japanese translation, add `OPENAI_API_KEY` to `.env` and restart. Select **Prepare AI search** to index saved posts. You can translate existing eligible posts using the sidebar button.

## Privacy and costs

Bookmarks are stored locally in `data/bookmarks.db`; `.env` and the database are excluded from Git. The app sends requests to X to sync and sends post text or search queries to OpenAI when using AI indexing, AI search, or translation. X and OpenAI API usage may incur charges, depending on your access and usage. Back up the database separately if needed.

## Limitations

X API access and pricing depend on your account and X's current terms. Article content and media depend on what the API returns. Demo search uses keywords only; it is not a simulation of semantic search. Windows startup has not yet been tested on a Windows machine.

## Feedback

Found a problem or have an idea? Please open an issue on GitHub.

## License

The source is available for personal and commercial use and modification; redistribution is restricted. See [LICENSE](LICENSE). This is a source-available project, not open-source software under the OSI definition.
