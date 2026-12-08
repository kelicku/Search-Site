# Windows test checklist

Purpose: confirm that a non-technical user can install and run the app on Windows using only
[START_HERE.md](../START_HERE.md) and the `Start-Windows.bat` / `Stop-Windows.bat` files.

Work through the sections in order. Tick each box, and note anything unexpected in the results table at the end.
Expected messages are quoted exactly as the launcher prints them.

---

## 0. Test machine

Use a **clean** Windows machine where Docker has never been installed. A virtual machine is fine.

- [ ] Windows 11, 64-bit (repeat on Windows 10 22H2 if the client uses it)
- [ ] At least 8 GB RAM and 40 GB free disk for the VM
- [ ] **Japanese-language Windows** if possible: the client is likely to use it, and it is where
      text-encoding problems show up. Otherwise set Settings → Time & language → Region →
      "Language for non-Unicode programs" to Japanese and restart.
- [ ] A **standard (non-administrator) user account** exists for test 9.

**Running Windows in a VM on Linux (virt-manager / KVM):**
- Get Windows 11 from Microsoft's Evaluation Center (free 90-day Enterprise evaluation).
- Docker needs **nested virtualization**:
  - Check with `cat /sys/module/kvm_intel/parameters/nested` (or `kvm_amd`); it should print `Y` or `1`.
  - In the VM's CPU settings, choose **host-passthrough**.
- In VirtualBox or VMware, enable "Nested VT-x/AMD-V" / "Virtualize Intel VT-x".

## 1. Get the files the way the client will

- [ ] Download the project as a **ZIP** through a browser, the way it will be delivered. Don't copy it
      over a shared folder: that skips Windows' "downloaded from the internet" mark and hides warnings.
- [ ] Extract it to a path containing **spaces and Japanese characters**, for example
      `C:\Users\<user>\Desktop\EC探索 ツール\`.
- [ ] If the Desktop is synced by OneDrive, also try a copy inside the OneDrive Desktop.

## 2. Start without Docker installed

- [ ] Double-click `Start-Windows.bat`.
- [ ] If SmartScreen appears ("Windows によって PC が保護されました"), "詳細情報" → "実行" works.
      Note whether it appeared.
- [ ] Expected: a console window showing **「Docker がインストールされていません。」** and the download link.
- [ ] The Japanese text is readable, not `?` or garbled characters.
- [ ] The window stays open until Enter is pressed.

## 3. Install Docker Desktop

- [ ] Install Docker Desktop with the default options (WSL 2). Note any extra prompts, such as
      `wsl --update` or a restart.
- [ ] **Do not restart or log off yet.** Close Docker Desktop if it opened.
- [ ] Double-click `Start-Windows.bat`. This checks that the launcher finds Docker before PATH is refreshed.
  - Expected: 「Docker を起動しています（最大4分）…」, then Docker Desktop opens by itself.
  - If Docker Desktop shows its first-run terms or sign-in screen, accept the terms and skip sign-in.
    Note whether the launcher kept waiting or timed out.

## 4. First start

- [ ] Expected sequence:
  1. 「初回設定ファイル (.env) を作成しています…」
  2. 「アプリを準備しています。初回は10〜15分ほどかかります…」, then Docker build output
  3. 「起動完了を待っています…」
  4. The browser opens on its own.
  5. 「起動しました！」 with the address and the admin token.
- [ ] Record the total time: ____ min
- [ ] The dashboard loads in the browser.
- [ ] The source dropdown lists platforms in three groups (EC platforms, marketplaces, directories).
- [ ] Open `.env` in Notepad. The folder may need "View → Show → Hidden items".
  - The Japanese comments are intact (for example the line with 楽天ウェブサービス).
  - `POSTGRES_PASSWORD` and `ADMIN_TOKEN` are long random strings, not `change-this-…`.
  - `FRONTEND_PORT` and `BACKEND_PORT` lines exist at the end.

## 5. Use the app

- [ ] Select **MakeShop**, set the maximum to about 20, and press 「検索開始」.
- [ ] The progress messages appear and results fill the table.
- [ ] Within a few minutes, contact pages and emails appear for some rows.
- [ ] Website and contact links in the table open in a new tab.
- [ ] Search, the filters and pagination work.
- [ ] Click 「CSVエクスポート」 and open the file by double-clicking it in **Excel**. The Japanese
      store names display correctly.
- [ ] Run **futureshop**, which needs the built-in browser (Playwright). Expected: results appear.
      This confirms Chromium works under Docker on Windows.
- [ ] Open ソース管理 and log in with the admin token from the console window. The source list appears.
- [ ] Open 検索履歴. Both jobs are listed.

## 6. Start again, stop, restart

- [ ] With the app running, double-click `Start-Windows.bat` again.
      Expected: same address, ready in under a minute, no port-change message.
- [ ] Double-click `Stop-Windows.bat`. Expected: 「停止しました。データは保存されています。」
- [ ] The browser page no longer loads.
- [ ] Start again. The results from test 5 are still there.
- [ ] **Restart Windows**, without opening Docker Desktop, then double-click Start.
      Expected: Docker Desktop starts by itself, and the app opens with the data intact.

## 7. Port conflicts

- [ ] Stop the app.
- [ ] Open PowerShell, run the following, and leave the window open:
      ```powershell
      $l=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,3000);$l.Start();Read-Host "holding 3000"
      ```
- [ ] In `.env`, set `FRONTEND_PORT=3000` and save.
- [ ] Start. Expected: 「ポート 3000 は他のアプリが使用中のため 3001 を使います。」, and the app opens on 3001.
- [ ] **Reserved ports (known gap).** Windows (Hyper-V/WSL) reserves random port ranges, and the
      launcher does not detect them yet. Run:
      ```powershell
      netsh interface ipv4 show excludedportrange protocol=tcp
      ```
      If 3000 or 8000 falls inside a listed range, note it in the results: startup would fail with
      "An attempt was made to access a socket in a way forbidden by its access permissions".

## 8. Error reporting

- [ ] Stop the app. In `.env`, set `FRONTEND_PORT=99999` and save.
- [ ] Start. Expected: 「起動に失敗しました。」, and `error-log.txt` appears in the folder.
- [ ] Restore `FRONTEND_PORT=3000` and start again. The app starts normally.

## 9. Non-administrator user

- [ ] Log in as the standard user account and double-click Start.
- [ ] Note what happens. Docker Desktop may require the user to be in the `docker-users` group,
      which an administrator adds in Computer Management → Local Users and Groups. If so, this
      step must be added to START_HERE.md.

## 10. API keys (only if you have one)

- [ ] Paste a key into `.env` (for example `YAHOO_APP_ID=…`) and save.
- [ ] Stop, then Start.
- [ ] That source no longer shows 「設定が必要」, and a job on it returns results.

## 11. Clean up

- [ ] Stop the app.
- [ ] Optionally delete all data:
      `docker compose -p jpdisc down -v` in PowerShell, from the project folder.
- [ ] Optionally uninstall Docker Desktop from Settings → Apps.

---

## Results

Windows version (`winver`): ________   Language: ________   Docker Desktop version: ________

| Test | Pass / Fail | Notes (exact message, screenshot file name) |
|---|---|---|
| 2. No Docker | | |
| 3. Install / auto-start Docker | | |
| 4. First start (time: __ min) | | |
| 5. Use the app (MakeShop / futureshop / CSV in Excel) | | |
| 6. Restart / stop / data kept | | |
| 7. Port conflict / reserved ports | | |
| 8. error-log.txt | | |
| 9. Non-admin user | | |
| 10. API key | | |

**When something fails, keep:**
- a screenshot of the console window;
- `error-log.txt`, if it was created;
- the output of `docker version`, run in PowerShell.
