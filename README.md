# My Journal

A desktop journal for Windows and Linux that looks like a leather-bound book lying open on your screen.
The window *is* the book: there's no frame or box around it. You see only the leather cover, the edges of
the pages and a ribbon bookmark, all drawn with smooth, anti-aliased edges and text. Pages turn smoothly,
in step with your screen whatever its refresh rate (60 Hz, 144 Hz, 240 Hz…).

Besides the journal itself, it has to-do and shopping lists, and sticky notes for your desktop.

![The journal in the Classic theme](docs/screenshots/journal-classic.png)

| Rustic | Café |
| --- | --- |
| ![Rustic theme](docs/screenshots/journal-rustic.png) | ![Café theme](docs/screenshots/journal-cafe.png) |

| To-Do | Sticky notes |
| --- | --- |
| ![To-Do list](docs/screenshots/todo-classic.png) | ![Sticky notes, with two peeled off onto the desktop](docs/screenshots/notes-rustic.png) |

| Settings | Find (Ctrl+F) |
| --- | --- |
| ![Settings](docs/screenshots/settings-classic.png) | ![Find in your journal](docs/screenshots/find.png) |

| A long day carries on to the next page |
| --- |
| ![A day's writing running from page 2 onto page 3](docs/screenshots/journal-continued.png) |

*(Everything in these screenshots is made up.)*

## Download

Everything's on the [latest release](https://github.com/morganbanet/my-journal/releases/latest):

- **Windows:** `my-journal-setup-<version>.exe`. Run it to install; it doesn't need Python, or an admin password. See **Windows installer** below for what it does, and for the warning Windows may show the first time.
- **Linux** (Ubuntu 24.04 or newer, Debian 13, Linux Mint 22, Pop!_OS 24.04 and others as new): `my-journal_<version>_amd64.deb`. See **Linux** below.

## Run it from the source

It needs Python 3 and PySide6 (Qt for Python). Install PySide6 once:

```
python -m pip install PySide6
```

Then double-click `journal.pyw`, or from a terminal:

```
python journal.pyw
```

On Linux, it also needs `cryptography` (for the encryption) and, to keep its key in your desktop's keyring, `secretstorage`:

```
python3 -m pip install PySide6 cryptography secretstorage
python3 journal.pyw
```

## Windows installer

The [latest release](https://github.com/morganbanet/my-journal/releases/latest) has `my-journal-setup-<version>.exe`, a Windows setup wizard, styled like the Classic theme, that you can give to anyone. They don't need Python. (To make it yourself, see **Building it** below.)

- It installs for just their Windows account (no admin password needed), adds a Start menu shortcut and, if they tick the box, a desktop shortcut.
- It's uninstalled like any other program, from **Settings → Apps**. Uninstalling removes the program and its Start with Windows entry, but **leaves their journal in place**.
- The installed app keeps the journal in `%APPDATA%\My Journal\journal.dat`, encrypted to the user's Windows account, instead of in `data\` next to the program.
- Installing a newer version over an old one keeps the journal. If the app is running, setup asks to close it first.
- The installer isn't code-signed (that needs a paid certificate), so the first time someone runs it, Windows SmartScreen may say **"Windows protected your PC"**. They click **More info → Run anyway**.

### Building it

After changing the app, bump `APP_VERSION` near the top of `journal.pyw`. Then run:

```
powershell -ExecutionPolicy Bypass -File installer\build.ps1
```

This needs PyInstaller (`python -m pip install pyinstaller`) and Inno Setup 6 (`winget install JRSoftware.InnoSetup`). The script draws the icon, packs the app with Python and Qt into `installer\build\dist`, and makes the setup file in `installer\Output`.

### Moving your own journal into the installed app

The script version keeps its journal in `data\journal.dat`, and the installed app uses `%APPDATA%\My Journal\journal.dat`. To carry your pages over, in the script version choose **Settings → export a backup**, then in the installed app choose **import a backup**. After switching, run only the installed app, because each copy points Start with Windows at itself.

## Linux

The release also has a `.deb` package, `my-journal_<version>_amd64.deb`, for Ubuntu 24.04 or newer, and others as new: Debian 13, Linux Mint 22, Pop!_OS 24.04 and so on. Install it by double-clicking it, or from a terminal:

```
sudo apt install ./my-journal_1.4.0_amd64.deb
```

- My Journal then shows in your apps menu. It installs to `/opt/my-journal` (and `my-journal` runs it from a terminal). Remove it with `sudo apt remove my-journal`, which **leaves your journal in place**.
- Your journal is kept in `~/.local/share/my-journal/journal.dat`. It's encrypted with a key of its own, kept in your desktop's keyring (GNOME Keyring or KWallet). Without a keyring, the key goes in `~/.local/share/my-journal-keys/`, readable only by your account.
- **Start when you log in** (in Settings) adds `~/.config/autostart/my-journal.desktop`.
- Your journal's password and a folder you choose work just as on Windows, and the files are the same: a journal kept in a synced folder opens on both Windows and Linux.
- Windows' handwriting fonts can't be shared, so on Linux the book is written in free lookalikes that come with it: Patrick Hand, Dancing Script and Gelasio (see `fonts/`).
- The system tray needs a desktop that has one: KDE, Cinnamon, Xfce and MATE do; on GNOME, add the *AppIndicator* extension. Without a tray, closing the book quits the app once no sticky notes are out.
- On Wayland desktops it runs through XWayland, so the book and your sticky notes stay where you put them.

To build the `.deb` yourself, on Linux with `python3 -m pip install PySide6 pyinstaller cryptography secretstorage`:

```
bash installer/build-linux.sh
```

It makes `installer/Output/my-journal_<version>_amd64.deb`.

## Using the book

- **Write**: click anywhere on a page and type. Your words go straight onto the ruled lines in handwriting. Each day starts on a new page, and everything saves as you type.
- **Pages don't scroll, like a real book**: write past the bottom line of a page and your writing carries on at the top of the next page, turning the page over for you if it's on the other side. The page it carries on to says *Monday, December 14, continued* at the top, and the days after it move along a page. Delete enough and it goes back onto one page. The arrow keys move from one page to the next too, and clicking a long day's first page puts you at the end of what's on it. Clicking and selecting never turn the page (only the corner does): click at the end of a page's last line and you stay on it until what you type goes onto the next.
- **Time stamps**: when you start writing on today's page, the time goes on a line of its own above what you write (in pencil grey, the way Windows writes times: *21:42* or *9:42 pm*). Come back to it after half an hour or more and the next thing you write gets a new one. It's only added at the end of the page, never when you're changing something you wrote earlier, and never on other days' pages. Turn it off in **Settings → Time stamps**.
- **Find** (**Ctrl+F**, or **find** at the top of any journal page): type words, a time, a date or a page number, and pick a result to turn to it.
  - **Words** find every page with all of them, newest first, each with the time it was written under and the words around the match. Picking one turns to the page they're on (a long day's second page, if that's where they are) with the words selected.
  - **A time**: *9pm* (any time in that hour), *9:42 pm*, *21:30*, or *morning*, *afternoon*, *evening* or *night* finds the time stamps then. *9:30* on its own finds both 9:30 am and 9:30 pm.
  - **A date**: *today*, *yesterday*, *monday*, *14 Dec*, *Dec 14 2025*, *14/12* or *2026-12-14* offers **Go to** that day. With no year, it's the most recent one.
  - **A page**: *page 12*, *p12* or just *12*, including a page a long day carries on to.
  - Nothing typed lists your latest pages. Use the arrow keys and Enter, or click.
- **Page 1** is the day you started the journal. It sits opposite the title page, where you can write your name.
- **Turn pages**: click the curled corner at the bottom of a page, press Page Up / Page Down, or use the scroll wheel (down for the next pages, up for the ones before), anywhere over the book. Each notch turns one spread, straight away, even while the last page is still turning; flick the wheel and the pages riffle through, the faster you scroll the further they go. A flick forwards from earlier pages stops at today (scroll on to carry on past it). Scrolling the other way stops a flick, or turns back a page that's still in the air. Click the corner again while a page turns and another follows it.
- **Today**: the bookmark hanging out the bottom (a ribbon, or a tea-bag tag in the Café theme) always takes you back to today's page, from anywhere in the book.
- **Tabs**: the coloured tabs on the right side switch between **Journal**, **To-Do**, **Sticky Notes** and **Settings**.
- **Move the book**: drag it by the leather cover. Right-click the cover for more options.
- **Minimize / close**: the two small brass buttons in the top-right corner of the cover. Closing the book doesn't quit the app: it keeps running in the system tray (see below).

### To-Do

The To-Do page has two lists: **Today** and **Soon**, each with its own "add a task…" line. Type on one and press Enter to add a task to that list. Click a box to tick a task off, with the scratch of a pencil: it stays where it is, crossed out, until you archive or clear it, and you can untick it if you clicked by mistake. The right-hand page, **Done**, is where they go when you archive them. Shift-click another box to tick (or untick) every box from the last one you clicked down to it, on any of the lists.

- **Shopping list:** while the To-Do pages are open, a **Shopping** list is tucked in between the left-hand pages, with a corner of it poking out over the cover. Click that corner and it slides out from between the pages, at a slight tilt; **tuck away ›** at its bottom slides it back in. It remembers which way you left it. Type on its "add an item…" line and press Enter. Ticking something off crosses it out where it is, so you can see what's in the basket and what's left (the number by the heading is what's still to get). Tick it again if you put it back. **clear ticked** takes the ticked-off things off it for good (it asks first). Click an item to change it, drag it up and down, or drag it onto the To-Do page (and a task from there onto the list: drag it to the poking-out corner and the list comes out to take it). A long list scrolls with the mouse wheel. On the other tabs it goes all the way in between the pages.
- **Past shopping lists:** once something's ticked off, **archive ticked** puts everything you've ticked off away together, dated and timed, and leaves the rest on the shopping list. **past lists ›** opens the **Shopping Lists** pages, a separate archive from the to-do one: each list sits there as a little note, with the day and time it was archived, newest first. Your shopping list stays tucked in at the side while you look. **newest at the top** at the top of the right-hand page turns them the other way up (oldest first), and **find** searches them, along with your tasks: pick something and the book turns to the list it was on and picks it out. Right-click one to put it back on the shopping list, or to delete it.

- **Moving tasks:** drag a task by its words to the other list (or onto the shopping note), or up and down within its own. A red line shows where it'll go, and the list it'll land in lights up. Right-click → **Move to Today**, **Move to Soon** or **Move to Shopping** does the same. Tasks from before there were lists are on Today.

- **When it was done:** ticking a task off notes when you did it. On the Done page it sits under the day you did it, with the time (*21:42*, or *9:42 pm*) pencilled in at the end of its line. Unticking it (click its box again) puts it back on the list and forgets the time.
- **Newest at the top:** click **oldest at the top** at the top of the Done page to switch it to **newest at the top**, so what you finished most recently comes first. Click again to switch back. The To-Do list itself stays in the order you wrote it.
- **Editing:** click a task's words to change them (Enter keeps the change, Esc leaves it as it was). Double-click a crossed-off task to change it.
- **Right-click a task**, on either page, for **Edit**, **Mark as done** (or **Not done yet**; **Got it** / **Not got yet** on the shopping list) and **Delete**. On the shopping list, once something's ticked off, it also has **Archive ticked-off shopping** and **Clear ticked-off shopping**.
- **Deleting:** **Delete** in that menu, or the × at the end of a task's line when you point at it. It always asks first.
- **Find** (**Ctrl+F** on the To-Do pages, or **find** at the top of the To-Do page): the same kind of Find box as the journal's. Type words from a task, or when it was done (*yesterday*, *14 Dec*), and it lists every task that matches: still to do, on the shopping list, crossed off and archived, each saying which and when it was added and done, and anything on a past shopping list, with when that list was archived. Pick one and the book turns to it and highlights it for a moment.
- **Archive:** crossed-off tasks stay on the To-Do page until you archive or clear them. Once something's crossed off, **archive crossed-off tasks** and **clear crossed-off tasks** appear under the lists. Archiving moves them to the **Done** page, on the right, with when you did them, grouped by day under headings like the To-Do page's (**Today**, **Yesterday**, **Tuesday 15 December**…), each with how many you did and the time beside each task. Right-click a crossed-off task → **Archive** puts just that one away. On the Done page, right-click → **Back to the To-Do page** brings one back (still crossed off), and ticking its box again puts it back on your list to do.
- **Clearing:** **clear crossed-off tasks** (or right-click a crossed-off task → **Delete all crossed-off tasks**) deletes the crossed-off tasks on the To-Do page (not the archive), and **empty the archive**, under the Done list, deletes what's on the Done page. Both ask first.
- **Scrolling:** a long list glides up and down with the mouse wheel, and a scroll bar down the page's outer edge (a little stitched strip of the cover, in each theme's own colours) shows where you are. Drag it, or click it to jump.

### Sticky notes

On the Sticky Notes pages, click a coloured pad to stick a new note on your desktop. `Ctrl+N` also makes one.

- Notes match the journal's theme: a crisp card held by a gold paper clip in Classic, a torn scrap of parchment held by a brass tack in Rustic, and a stitched card stuck down with washi tape in Café. They change when you switch theme.
- Drag a note by its top bar and resize it from the bottom-right corner.
- The buttons along the top: **+** makes a new note, the pin keeps a note above other windows, the coloured dots change its colour, **—** tucks it away and **×** deletes it.
- Under **Your Notes**, **show all** and **hide all** put every note on your desktop or tuck them all away. **delete all** removes every note, including tucked-away ones, after asking you to confirm.
- If notes are open when you close the book, they stay on your desktop. Click the book button on any note to open the journal again.

## System tray

My Journal lives in the system tray (by the clock) and keeps running when you close the book.

- Click the tray icon to open your journal.
- Right-click it to open your journal, lock it (**Lock journal**), make a new sticky note, **show all sticky notes**, **hide all sticky notes**, or quit.
- To quit completely, choose **Quit My Journal** from the tray menu, or right-click the book.
- Opening the app again while it's running just brings the book back up, so there's only ever one copy.
- If you don't see the icon, Windows may have tucked it under the **^** arrow next to the clock. You can drag it out onto the taskbar to keep it in view.

## Settings

- **Theme**: *Classic* (the default: chestnut leather, neat cream pages), *Rustic* (worn leather, torn parchment) or *Café* (a kraft cover with a cloth spine and copper corners, pages held down with washi tape, a coffee cup on the title page and a tea-bag tag for a bookmark).
- **Ruled lines** and **Margin line**: turn the lines on the pages on or off.
- **Title page**: show or hide the "My Journal" page at the front. When it's hidden, page 1 sits on the left.
- **Flip the book**: read it back to front. Today is page 1, and pages turn the other way: click the curled corner on the left page to go back to earlier days, and the corner on the right page to come forward again.
- **Time stamps**: on by default. The time goes above what you write when you start writing on today's page (see **Using the book**).
- **Typing sounds**: keyboard sounds as you type in the journal, the to-do list and sticky notes. The app plays `.wav` files from a `sounds` folder next to `journal.pyw`: `key*.wav`, `space*.wav` and `enter*.wav` for typing, `page*.wav` for a page turn, `pop*.wav` for a sticky note and `slip*.wav` for the shopping list sliding out or tucking away, and `scribble*.wav` for ticking something off. Each kind can have several files, picked at random, so you can swap in your own. Without the folder the app is silent.
- **Page turn sound**: the sound of a real page turning, whenever a page turns. Turning it off doesn't silence the sticky-note sound: that one plays at the typing volume instead.
- **Start with Windows**: on by default. The journal starts when you sign in to Windows and waits in the system tray, with your sticky notes on the desktop. Turn it off to stop that.
- **Volume**: the typing sounds and the page turn sound each have their own slider, next to their switch. You hear a key or a page as you slide it. A sound's slider fades while that sound is off, and you can still set it then. The sticky-note and shopping-list sounds follow the page turn's volume (the shopping list's is off when the page turn sound is).

The page opposite Settings shows a few numbers about your journal, and **Where it's kept**, with links to keep it in a folder you choose (see below). Under **Lock it when…** you choose when it locks itself (see **Locking it** below), and whether a password or a PIN opens it. Its **Backups** section has **export a backup** and **import a backup** (see below).

## Your data

Everything (journal pages, to-dos, sticky notes and settings) is saved in `data/journal.dat` next to `journal.pyw`.
To keep the data somewhere else, set the `JOURNAL_DATA` environment variable to a file path.

### Encryption

The journal file is encrypted with Windows' built-in Data Protection (DPAPI). Only your Windows account on this PC can open it, and you never have to type a password. Nothing extra needs installing. (On Linux, it's encrypted with AES-256-GCM using a key kept in your desktop's keyring: see **Linux** above.)

If you used an older version, your old unencrypted `data/journal.json` is encrypted into `journal.dat` the first time the new version saves, and the old file is overwritten and removed.

Because the file is tied to your Windows account, copying `journal.dat` to another PC won't work, and neither will opening it after Windows is reinstalled. To use your journal on more than one PC, keep it in a folder you choose (below), or use a backup.

### Your journal's password or PIN

Your journal opens with **a password** or **a 4-digit PIN**, whichever you'd rather. It's one or the other, and it's used for everything that asks: **locking the book**, and keeping it in a folder you choose. Choose it in **Settings**, on the This Journal page, next to **and open it with**, or the first time something needs it. It can't be recovered if you forget it. (Wherever else this page says *your journal's password*, it means your PIN if you've chosen that instead.)

**To swap one for the other,** click the one you'd like next to **and open it with**. **To change it,** choose **change your journal's password**, or **change your PIN**, just below. Type the one you have now, then the new one twice. Everything that uses it switches to the new one: the journal on this PC, and the copy in your folder.

- **A PIN** opens your journal as soon as the fourth digit's in. After 5 wrong ones in a row, each one more has to be waited for: half a minute at first, and up to a quarter of an hour. Starting My Journal again doesn't get round it.
- **How safe is a PIN?** Four digits are much easier to guess than a password. On this PC, a journal that asks for a PIN when it starts is locked to your Windows account as well, so a copy of its file is no use without that. But a journal in a folder is locked with the PIN alone, and anyone who got hold of that file could work the PIN out in under an hour. If you keep your journal in a folder, a password is much safer.

- If your journal is in a folder, the drive has to be plugged in to change it.
- **On your other PCs**, the next time they look at the folder, the book closes up to a **Waiting for your password** page (with a padlock) in place of the journal, to-dos and sticky notes, so it never looks empty and nothing gets written into a copy that's out of date. Click **type the password** there (or in Settings, which still opens) and everything comes back. Settings also has **keep it on this PC only**, to use that PC's own copy instead. A PC set to ask for the password at start-up takes the new password there. The same happens if you install My Journal on a PC that ran an older copy with a different password.

### Locking it

**To lock it now,** press **Ctrl+L**, or choose **Lock journal** in the tray menu. The book goes to the tray, locked, and opens again with your journal's password. If your journal hasn't got a password yet, you choose one first.

In **Settings**, on the This Journal page, under **Lock it when…**, choose any of these, all of them, or none:

- **My Journal starts**
- **the book's minimized**
- **it's closed to the tray**
- **it's left alone for** never, 5, 10, 15 or 25 minutes

**My Journal starts:** from then on, My Journal asks for the password every time it starts, including when it starts with Windows. **Quit** on that box closes the app.

- **For a journal kept on this PC:** you type your journal's password (or choose one, if it hasn't got one yet). The journal file is then locked with it instead of your Windows account, so not even your own Windows sign-in opens it without the password. (With a PIN, it's locked with both.) **It can't be recovered:** if you forget it, the journal can't be opened.
- **For a journal kept in a folder:** you type the journal's own password to turn it on, and this PC stops remembering it. Other PCs aren't affected, and each one has its own setting.
- **To turn it off,** type the password again. The journal then goes back to being locked to your Windows account, and opens without asking.

**The book's minimized / it's closed to the tray:** the book locks, and opening it from the tray asks for the password. With **minimized** on, minimizing (with its button or from the taskbar) tucks the book into the tray instead of the taskbar, so it can't be reopened without the password.

**It's left alone for:** when you haven't typed, clicked, scrolled or moved the mouse in My Journal for that long, the book locks itself and goes into the tray. It waits while a question box is open.

These three don't need **My Journal starts**: they use your journal's password, and turning one on when you haven't set a password yet asks you to choose one first.

This only covers the book. Sticky notes stay on your desktop as they are, and **Show all sticky notes** in the tray still works without the password.

### Keeping it in a folder you choose

In **Settings → Where it's kept**, choose **keep it in a folder** and pick any folder, for example `E:\Journal` on an external drive.

- **The first time**, you type your journal's password (or choose one, at least 6 characters, if it hasn't got one yet). The journal is saved in that folder as `journal.myjournal`, locked with AES-256 and that password, so My Journal on any PC can open it. **The password can't be recovered.**
- **On another PC**, install My Journal, plug in the drive, and choose the same folder. It finds the journal there and asks for the password once. After that, that PC remembers it. What was in that PC's book before is kept as `before-switch-<date>.dat` in its data folder, just in case.
- **Each PC keeps its own window position and Start with Windows setting.** Everything else is shared.
- **If the drive is unplugged** while the app is running, or when it starts, you get a message and the page shows "not connected". You can keep writing: changes are saved on this PC and copied to the folder as soon as the drive is back.
- **Changes from another PC** are picked up within a few seconds of the drive being plugged in.
- **If both PCs changed it** (you wrote on this PC while the drive was away, and someone wrote on another PC meanwhile), the book takes the other PC's version. This PC's changes are saved next to the journal as `journal-changes-from-<pc>-<date>.myjournal`. To look at them, use **import a backup** with your journal's password. Importing replaces what's in the book.
- **change folder** moves the journal to a new folder with the same password, and leaves the old copy where it was. **keep it on this PC only** goes back to the normal file locked to your Windows account, and leaves the folder's copy for you to delete.
- This PC still keeps its own encrypted copy in the data folder as a fallback, so it works while the drive is away.

### Backups

In **Settings**, on the This Journal page:

- **export a backup** saves everything into one `.myjournal` file, locked with a password you choose (at least 6 characters). The backup is encrypted with AES-256, so it's safe to keep on a USB stick or in cloud storage. **The password can't be recovered.** Without it, the backup can't be opened.
- **import a backup** opens a `.myjournal` file with its password and replaces everything in your journal with it, after asking you to confirm. Your current journal is kept first as `data/before-import-<date>.dat`, just in case. The book's position on screen and the Start with Windows setting stay as they are on this PC.

### Logins from earlier versions

Up to version 1.3.11, My Journal had a **Passwords** tab, a browser extension and an Android app. They're gone now. If your journal still has logins from then, My Journal asks what to do with them when the book opens, and leaves them where they are until you've said:

- **Delete them** takes them out of your journal for good (and out of the copy in your folder, if you keep it in one).
- **Save to a file first** writes them to a `.csv` file that browsers and other password apps can import, then offers to delete them from My Journal. Anyone who opens that file can read your passwords, so delete it once your new password app has them.
- **Not now** asks again the next time My Journal starts.

If you added the extension to your browser, you can remove it there: it has nothing to fill in any more. The app on your phone still has the copy of your logins it last had, but can't be kept in step any more. Uninstalling it removes that copy.
