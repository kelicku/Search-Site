# はじめにお読みください ／ Start here

（English below）

## Windows をお使いの方：JPStoreDiscovery.exe（いちばん簡単）

インストールは不要です。**`JPStoreDiscovery.exe` をダブルクリックするだけ**で使えます。

1. `JPStoreDiscovery.exe` を、デスクトップなど分かりやすい場所に保存します。
2. ダブルクリックします。
   - 「Windows によって PC が保護されました」と表示された場合は、**「詳細情報」→「実行」** を押してください（初回のみ）。
3. 黒いウィンドウが開き、数秒〜数十秒でブラウザが自動で開きます。
4. 使い終わったら、**黒いウィンドウを閉じる**と終了します。

- データ（検索結果・設定）は自動で保存され、次回もそのまま使えます。保存先: `%LOCALAPPDATA%\JPStoreDiscovery`
- 楽天・Yahoo! などのAPIキーは、画面上部の **「設定」** から入力できます（ファイルの編集は不要です）。
- 新しいバージョンに更新するときは、exe ファイルを置き換えるだけです。データはそのまま残ります。
- アンインストール: exe ファイルと `%LOCALAPPDATA%\JPStoreDiscovery` フォルダを削除します。
- 必要なもの: Windows 10 / 11（64ビット）と Microsoft Edge（Windows に標準搭載）。
- うまく動かない場合は、`%LOCALAPPDATA%\JPStoreDiscovery\logs\app.log` を担当者に送ってください。

## Linux をお使いの方：JPStoreDiscovery-linux-x86_64

こちらも1ファイルだけで動きます（Ubuntu 22.04 以降、Debian 12 以降など）。端末で次を実行します。

```bash
chmod +x JPStoreDiscovery-linux-x86_64     # 初回のみ（実行できるようにする）
./JPStoreDiscovery-linux-x86_64
```

- ブラウザが自動で開きます。終了するには **Ctrl+C** を押します。
- データの保存先: `~/.local/share/JPStoreDiscovery`
- JavaScript を使うページ（futureshop など）には Chrome / Chromium / Edge を使います。どれも入っていない場合は、初回だけ自動でダウンロードします（約300MB）。
- 「Chromium cannot start」と表示された場合は、一度だけ次を実行してください: `sudo ./JPStoreDiscovery-linux-x86_64 --install-browser-deps`
- **画面のないサーバー（VPS）** で動かす場合: アドレスと一緒に表示される `ssh -L …` のコマンドをお使いのパソコンで実行し、そのアドレスをブラウザで開きます。

以下は、Docker を使う方法（Mac、または複数人で使うサーバー向け）です。

## 国内ECサイト探索システムの使い方（Docker 版）

プログラミングの知識は必要ありません。作業は「Docker Desktop のインストール」と「ファイルのダブルクリック」だけです。

### 1. 準備（最初の1回だけ）

1. **Docker Desktop** をインストールします。
   - ダウンロード: https://www.docker.com/products/docker-desktop/
   - 画面の案内に従ってインストールし、パソコンを再起動します。
   - Docker Desktop を一度開き、利用規約に同意します。アカウント登録は不要です（「Skip」で進めます）。
2. このフォルダを、デスクトップなど分かりやすい場所に置きます（ZIP の場合は先に「すべて展開」してください）。

### 2. 起動する

| お使いのパソコン | ダブルクリックするファイル |
|---|---|
| Windows | `Start-Windows.bat` |
| Mac | `Start-Mac.command` |
| Linux | `Start-Linux.sh` |

- 黒い画面（ターミナル）が開き、自動で準備が進みます。
- **初回は10〜15分ほどかかります。** 2回目以降は数十秒です。
- 準備ができると、ブラウザが自動で開きます。開かない場合は、黒い画面に表示されたアドレス（例: `http://localhost:3000`）をブラウザに入力してください。

### 3. 使う

1. 「検索元プラットフォームを選択」で、検索したいサイトを選びます（最初は **MakeShop** がおすすめです）。
2. 「検索開始」を押します。見つかったECサイトが下の表に追加されていきます。
3. 「CSVエクスポート」で、結果を Excel で開ける形式で保存できます。

### 4. 終了する

`Stop-Windows.bat`（Mac は `Stop-Mac.command`、Linux は `Stop-Linux.sh`）をダブルクリックします。データは保存されたままです。

### 困ったときは

| 症状 | 対処 |
|---|---|
| 「Docker がインストールされていません」 | 手順1の Docker Desktop をインストールし、パソコンを再起動してください。 |
| 「Docker が起動していません」 | Docker Desktop を開き、左下が緑色（Running）になってから、もう一度起動ファイルをダブルクリックしてください。 |
| Windows で「Windows によって PC が保護されました」 | 「詳細情報」→「実行」を押してください。 |
| Mac で「開発元を確認できないため開けません」 | ファイルを **右クリック →「開く」→「開く」** を押してください（初回のみ）。 |
| Linux でダブルクリックしても動かない | フォルダ内で右クリック →「端末で開く」→ `./Start-Linux.sh` と入力して Enter。 |
| 「起動に失敗しました」 | フォルダ内にできた `error-log.txt` を担当者に送ってください。 |
| 「ソース管理」の管理者トークンが分からない | 起動時の黒い画面に表示されます。またはフォルダ内の `.env` ファイルをメモ帳で開き、`ADMIN_TOKEN=` の後ろの文字列です。 |

### 楽天・Yahoo! などのAPIキーを設定する（任意）

一部の検索元（楽天市場、Yahoo!ショッピング、gBizINFO、検索API）はAPIキーが必要です。キーがない検索元には画面で「設定が必要」と表示されます。

1. フォルダ内の `.env` ファイルを **メモ帳**（Mac は「テキストエディット」）で開きます。
   - `.env` が見えない場合: Windows はエクスプローラーの「表示」→「隠しファイル」にチェック。Mac は Finder で `Command + Shift + .` を押します。
2. 例: `YAHOO_APP_ID=` の後ろに、取得したキーを貼り付けて保存します。
3. 終了ファイル → 起動ファイルの順にダブルクリックすると反映されます。

### ご注意

- 収集したメールアドレスに広告・営業メールを送る場合は、**特定電子メール法**（オプトイン規制）と **個人情報保護法** を守ってください。
- 各検索元サイトの利用規約を確認してから利用してください。
- `.env` ファイルにはパスワードが入っています。他人に送らないでください。

---

## English

### Windows: JPStoreDiscovery.exe (easiest)

There is nothing to install. **Double-click `JPStoreDiscovery.exe`.**
- If Windows shows "Windows protected your PC", choose **More info → Run anyway**. This is needed once.
- A console window opens, then your browser opens on the app. **Close the console window to stop the app.**
- Results and settings are saved in `%LOCALAPPDATA%\JPStoreDiscovery` and kept between runs and updates.
- Enter API keys on the **設定** (Settings) page.
- To update, replace the `.exe`.
- To uninstall, delete the `.exe` and that folder.
- Requires Windows 10/11 64-bit and Microsoft Edge, which comes with Windows.
- If something goes wrong, send `%LOCALAPPDATA%\JPStoreDiscovery\logs\app.log` to your support contact.

### Linux: JPStoreDiscovery-linux-x86_64

One file as well; it runs on Ubuntu 22.04+, Debian 12+ and similar.

```bash
chmod +x JPStoreDiscovery-linux-x86_64     # once
./JPStoreDiscovery-linux-x86_64
```

- The browser opens automatically. Press **Ctrl+C** to stop.
- Data is saved in `~/.local/share/JPStoreDiscovery`.
- For JavaScript-heavy sources such as futureshop, the app uses Chrome, Chromium or Edge if one is
  installed. If none is, it downloads Chromium once (about 300 MB).
- If you see "Chromium cannot start", run once: `sudo ./JPStoreDiscovery-linux-x86_64 --install-browser-deps`
- **On a server without a screen:** run the `ssh -L …` command the app prints on your own computer,
  then open the address it shows.

The steps below use Docker (Mac, or a shared server).

### Setup (once)
1. Install **Docker Desktop** from https://www.docker.com/products/docker-desktop/, restart the computer,
   open Docker Desktop once and accept its terms. You can skip signing in.
2. Put this folder somewhere easy to find. If you downloaded a ZIP, extract it first.

### Start
Double-click `Start-Windows.bat`, `Start-Mac.command` or `Start-Linux.sh`.
- The first start takes 10–15 minutes. Later starts take seconds.
- Your browser opens automatically when the app is ready. If it doesn't, type the address shown in the
  window (for example `http://localhost:3000`) into your browser.
- Everything is set up automatically: passwords, the admin token, and free ports.

### Use
Choose a source under 「検索元プラットフォームを選択」 and press 「検索開始」. **MakeShop** is a good first try.
Results appear in the table. Use 「CSVエクスポート」 to save them for Excel.

### Stop
Double-click `Stop-Windows.bat`, `Stop-Mac.command` or `Stop-Linux.sh`. Your data is kept.

### Troubleshooting
- **Windows SmartScreen warning:** choose "More info" → "Run anyway".
- **Mac "unidentified developer" warning:** right-click the file → Open → Open. This is needed once.
- **Linux:** if double-clicking does nothing, open a terminal in the folder and run `./Start-Linux.sh`.
- **Start failed:** send `error-log.txt` from this folder to your support contact.
- **Admin token:** it is shown when the app starts. You can also find it after `ADMIN_TOKEN=` in the `.env` file.

### API keys (optional)
Some sources need API keys: Rakuten, Yahoo! Shopping, gBizINFO, and a search API.
1. Open `.env` in Notepad (or TextEdit on a Mac).
2. Paste each key after its name, for example after `YAHOO_APP_ID=`, and save.
3. Run Stop, then Start.

### Please note
- Follow Japan's 特定電子メール法 (opt-in rules) and 個人情報保護法 before emailing collected addresses.
- Check each source's terms of service.
- Never share the `.env` file. It contains passwords.
