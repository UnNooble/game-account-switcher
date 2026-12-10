# Changelog

## Unreleased
- New **Settings** page (··· → Settings): every setting is one row with a short name and a drop-down, so one
  click picks the value: Hide windows, OBS, Close button, Animations, Update check. The setup screens (Riot Client
  location, Appear offline, Stats overlay) and the log file are in its Setup list.
- The ··· menu is down to five actions: Settings, Check logins, Back up, Restore, Check for updates.

## 3.14.0
- **OBS when the game starts** (··· menu): *Nothing* (default), *Open it* or *Record*. Once VALORANT is running:
  - *Open it* starts OBS on screen, not recording (an open OBS is left as it is).
  - *Record* makes OBS record with your own OBS settings. A closed OBS is opened in the tray, recording. An open
    OBS is asked to record through its remote control (Tools → WebSocket Server Settings → Enable, once), then
    minimized: to the tray if OBS's "Always minimize to system tray" setting is on, otherwise to the taskbar.
  - You stop the recording in OBS yourself. If Windows has reserved OBS's port (4455 is often taken by Hyper-V,
    WSL or Docker), the app says to switch OBS to port 4444.

## 3.13.0
- Add an account the way you sign in to Riot: buttons for Google, Apple, Facebook, Xbox, PlayStation and Other,
  like Riot's own sign-in page. The app opens Riot's sign-in window, ticks *Stay signed in* and presses that
  button; you finish in the window or browser that opens, and the app saves the login and starts the game. No password is stored for these accounts, and you never have to sign
  out of the account that was signed in before (the app keeps its saved login and brings it back when you switch).
- A new account without a name is named after its Riot ID.
- *Sign in again* on an account without a saved password shows the same sign-in buttons.

## 3.12.1
- Fixed: closing the app could show an "invalid command name" error box, because timers still waiting
  (status updates, the update check, animations) fired after the window was gone. They're now canceled first.
- Fixed: Quit from the tray icon could fail with an error.
- Unexpected errors are now written to log.txt (code locations and the error text only, no passwords), so
  problems can be tracked down.

## 3.12.0
- Opening the app again (Start menu, desktop or taskbar shortcut) while it's already running brings its window
  back to the front instead of saying it's already open. An account's desktop shortcut also starts that account.
- Tidy up after the game starts now closes the Riot Client and Overwolf/Tracker windows the same way their X
  button does, so they leave the taskbar and wait next to the clock instead of sitting minimized.

## 3.11.0
- Tray icon next to the clock: right-click it to play any account, open the window, or quit. The close button
  asks whether to keep the app in the tray or quit (with "Don't ask again"); change it in ··· → *Close button*.
- Tidy up after the game starts: once VALORANT is running, the app goes to the tray and the Riot Client and
  Overwolf/Tracker windows are minimized (not closed: the game and the overlay need them). ··· → *After the
  game starts* turns it off.
- Account icons: click an account's icon to pick one of 12 emblems and a color, or upload your own picture.
  Every click applies right away.
- Each card shows when you last played that account, and a small "Sign-in needed" note when Riot will ask you
  to sign in again.
- Search box (from 3 accounts): finds accounts by nickname, Riot ID or Riot username.
- Drag cards to put them in any order: the card lifts off and follows your mouse like a window, an empty slot
  shows where it will land, and it glides into place when you let go. The list only scrolls if it's taller
  than the window.

## 3.10.0
- New look: a tactical HUD style. Panels and buttons have cut corners, titles, names and buttons use the
  Chakra Petch font (bundled), and the account you used last stands out with a red edge and a red-tinted card.
- Animations: buttons fade on hover and shrink with a flash of light when clicked, cards fade when you point at
  them and sweep in when the app opens, the progress bar has a moving shine while switching, and dialogs and
  menus fade in. Turn them off in ··· → *Animations*.
- Fixed: the status text ("Starting…") now shows as soon as you click Play.
- Fixed: the letter badges on account cards were missing their background.

## 3.9.2
- The app now checks for updates every time it opens (before: once a day). If there's a newer version, the banner shows; if not, nothing changes.

## 3.9.1
- Cleaner 2FA box: wider, two buttons in the main row (*I approved it* and *Submit Code*), and *Email me a code instead* as a small link underneath.

## 3.9.0
- Stats overlay: a second switch at the top. When it's on, the app opens the Valorant Tracker app (through Overwolf) with the game so its overlay shows in-game. Overwolf and the Tracker app are separate free programs: the first time, the app opens the official download page and then finds them for you. ··· → *Stats overlay setup* repeats this.
- The taskbar now shows the app's own icon instead of the Python one.

## 3.8.0
- Roomier window: larger default and minimum size, the header split into two rows (title and buttons, then the hint and the Appear offline switch), and more space around cards and buttons.
- The app is now called *Game Account Switcher* (no Riot trademarks in its name). The installer is `GameAccountSwitcher-Setup-x.y.z.exe`, shows the terms before installing, and includes the license and third-party notices. The in-app footer and README carry Riot's non-endorsement notice.
- Appear offline: a switch at the top of the window. When it's on, the app launches the game through Deceive, which hides your chat status from friends. Deceive is a separate free program: the first time you turn the switch on, the app opens its official download page and then finds the downloaded `Deceive.exe` for you. ··· → *Appear offline setup* repeats this.

## 3.7.0
- Update notice: the app checks GitHub once a day for a newer release and shows a "Version X is available" banner with a Download button. ··· → *Check for updates* checks on demand, and *Automatic update check* turns it off. One anonymous request, no account data; silent when offline. Works once the repository's releases are public.

## 3.6.3
- `Build-Installer.cmd` opens the installer window when it finishes (Next > Finish, desktop icon ticked).

## 3.6.2
- The verification code is typed one digit per box and read back to check (it used to be pasted into one box and landed shifted).
- The code box says where Riot sent the code: email (with the partly hidden address), Riot Mobile, authenticator or text message.
- A "resend" button is never pressed by mistake.

## 3.6.1
- Fixed "couldn't fill in the Riot window": on current Riot Clients the process is named `Riot Client` (with a space) and the script only accepted `RiotClient*`. It now matches the process, not the title, and logs what Windows can see if nothing matches.

## 3.6.0
- Riot removed the background login service (it answers HTTP 404), so the app now fills in Riot's own sign-in window: it sets the username and password boxes, ticks "Stay signed in" and presses the arrow using Windows UI Automation. No keystrokes or mouse clicks are simulated.
- The password goes to the bundled PowerShell script (`assets/riot_ui.ps1`) over stdin only.
- 2FA codes and Riot Mobile approvals are asked for in the app and entered into Riot's window for you. "Email me a code instead" is offered on the Riot Mobile page. Captchas still need you.

## 3.5.3
- When Riot refuses the automatic sign-in, the message and log say why (HTTP code and Riot's error name, never the password).

## 3.5.2
- Add Account needs only username + password (name optional).
- Adding an account that already exists refreshes it and plays it instead of failing.

## 3.5.1
- The ··· menus close when you click elsewhere, press Esc, or click the button again.
- The game starts sooner after a first-time or re-sign-in: the app asks Riot to start the game right after sign-in instead of waiting ~25 s, and saves the login while the game is starting.

## 3.5
- Redesigned window: larger default size, one clear list, two buttons up top (Add Account and ···), rounded buttons and cards, questions asked in small in-app sheets.
- If the game is already open and you pick another account, the app asks "Close the game and switch?".

## 3.4
- 2FA handled inside the app (code box, or wait for Riot Mobile).

## 3.3
- Backup / Restore to move your own accounts to another PC or USB stick (passphrase-encrypted, scrypt + authenticated AES).
- "Check logins" status panel.

## 3.2
- Real Windows installer (Start menu, desktop icon, uninstaller, no Python needed), app icon, per-account desktop shortcuts, uninstall cleanup option.
- "Save the account that's already signed in".

## 3.0 – 3.1 (from 2.x)
- One Riot restart per switch instead of two; recognises the newer `Riot Client.exe` process; shows each account's Riot ID; duplicate-account detection; offline token refresh; slow PowerShell signature check replaced by install-folder checks; old mouse-automation leftovers removed.
