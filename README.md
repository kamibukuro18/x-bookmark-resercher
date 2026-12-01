# X Bookmark Search

自分のXブックマークをローカルのSQLiteへ保存し、検索する個人用Webアプリです。現在は **Phase 1**（公式X APIによる同期とSQLite FTS5全文検索）を実装しています。

## 起動（macOS）

macOSでターミナルを開き、次の一行だけを実行します。

```bash
./run.sh
```

初回だけ依存パッケージを自動的に取得します。`uv` がない場合は `brew install uv` で導入してください。停止はターミナルで `Ctrl+C` です。

## 起動（Windows）

1. [Python 3.11以降](https://www.python.org/downloads/windows/)をインストールします。Python Launcher（`py`）もインストールしてください。
2. GitHubからプロジェクトをダウンロードして展開し、フォルダ内の `start-windows.bat` をダブルクリックします。初回起動時は必要なライブラリをインストールします。
3. ブラウザにアプリが表示されます。起動中は黒いウィンドウを開いたままにし、終了するときはそのウィンドウで `Ctrl+C` を押します。

初回起動時に `.env` がない場合はテンプレートから作成されます。Xとの同期やAI検索を使うには、アプリを終了して `.env` に認証情報を設定してから起動してください。Macの保存済みブックマークを使う場合は、Macの `data/bookmarks.db` をWindows側の同じ場所にコピーします。

## X APIの設定

1. [X Developer Console](https://developer.x.com/en/portal/dashboard) で承認済みのDeveloperアカウント、Project、Appを用意する。
2. AppでOAuth 2.0（PKCE）を有効化し、`bookmark.read`、`tweet.read`、`users.read`、`offline.access` を許可する。
3. 「Keys & Tokens」からClient ID、発行画面で表示された**アクセストークン**と**リフレッシュトークン**を `.env` に設定する。まずテンプレートをコピーする。

```bash
cp .env.example .env
```

4. `.env` の各値を設定し、アプリ左の「Xから同期」を押す。

```dotenv
X_CLIENT_ID=...
# X Consoleで機密クライアントとして設定されている場合のみ必要
X_CLIENT_SECRET=...
X_USER_ACCESS_TOKEN=...
X_REFRESH_TOKEN=...
```

Xのブックマーク取得はOAuth 2.0のユーザーコンテキストが必要で、App-onlyトークンでは動きません。アクセストークンは2時間で期限切れになります。リフレッシュトークンを使うにはClient IDが必要で、X Consoleでアプリが機密クライアントの場合はClient Secretも追加してください。アプリは同期時にトークンを更新し、新しい値を`.env`へ安全に保存します。公式APIは1回あたり最大100件を返すため、アプリはページ送りを自動で繰り返します。

## 保存先とバックアップ

データベースは `data/bookmarks.db` です。このファイルをコピーすればバックアップできます。`.env` とDBはいずれもGit管理対象外です。

## 現在の検索方式と次段階

Phase 1はSQLite FTS5を使い、本文・投稿者・将来追加するAI要約・タグを対象に高速検索します。本文に検索語が直接含まれる投稿を最優先にするため、製品名などの検索に強い構成です。

## AI検索（意味検索）

`.env` に `OPENAI_API_KEY` を追加し、アプリ左の「AI検索を準備」を一度押してください。投稿本文を `text-embedding-3-small` でEmbedding化し、SQLiteに保存します。以後はAI検索で「ブラウザ操作を任せるツール」のような意味ベースの検索ができます。

初回のEmbedding生成だけOpenAI APIへ投稿本文を送信します。要約を全件生成する処理は行いません。Embeddingは一度作成した投稿には再実行せず、新規同期分だけが未処理として残ります。

## 新規投稿の自動翻訳

`OPENAI_API_KEY` が設定されている場合、同期時に新しく取得した英語・中国語の投稿だけを日本語へ翻訳し、カードに原文と併記します。既存ブックマークの一括翻訳は行わないため、初期コストは発生しません。

## X記事

同期時にX APIの`article`フィールドも取得します。記事が含まれる投稿は、記事タイトルと本文の抜粋を「X記事」としてカード表示し、本文も全文検索の対象にします。すでに保存済みのブックマークも、次回同期で取得可能なArticleデータを補完します。
