# Play CS2 with phone vibration

You need a Windows PC with CS2, an Android 8 or newer phone, and a home network. Connect your phone to your home Wi-Fi. Your PC can use Wi-Fi or Ethernet.

## 1. Start HaptiCS on your PC

1. Close CS2. If you downloaded HaptiCS as a ZIP, right-click it and choose **Extract All**.
2. Open **Server (PC)** and double-click **Launch.cmd**. The first run needs internet access and may take a minute. If it asks for Python, install [Python 3.11 or newer for Windows](https://www.python.org/downloads/windows/) with the default options, then double-click **Launch.cmd** again.
3. Leave **Install on start** checked and click **Start Server**. If Windows Firewall asks, allow Python on **Private networks** only.
4. Look for **Running**. Keep the window open. The log shows your PC's name.

## 2. Connect your phone

1. Open the HaptiCS APK on your phone and tap **Install**. If you only have the source files, see the [Android build guide](Client%20%28Phone%29/BUILD_GUIDE.md) to make the APK.
2. Open HaptiCS on your phone. Wait a few seconds for nearby PCs to appear.
3. Tap your PC's name and allow notifications.
4. Click **Test Vibration** on the PC. Your phone should buzz twice.

## 3. Play

Start CS2 and join a practice match. The PC should show **GSI Connected** once the game starts sending updates. You can lock your phone while playing.

**Next time**, double-click **Launch.cmd**, click **Start Server**, then tap your PC's name on your phone.

**When you finish**, tap **Disconnect** on your phone and click **Stop Server** on your PC.

## Adjust the vibrations

Open **Weapon & jump settings** on your PC and search for an item.

- **Single shot** controls isolated shots and the first shot of a burst. Rapid follow-up shots and groups of shots reported together always use 100%. Pulse length varies by weapon.
- **Damage** always uses 100% when you lose health, including fatal hits. Your phone must support adjustable vibration to reproduce the requested strength.
- **Jump** applies to all items. It estimates jumps from movement and only works when CS2 sends enough position updates.

Click **Test** to feel a setting or **Reset** to restore its default. Changes save automatically. You can switch each type of feedback on or off on your phone.

## If something goes wrong

- **PC missing from the list** — Check both devices are on the same home network. Avoid guest Wi-Fi and VPNs. Select Wi-Fi or Ethernet on the PC. In Windows Firewall, allow Python on private networks. If your router blocks discovery, tap **Enter address manually**, enter the address and port shown on the PC, then tap **Connect**.
- **Port busy** — Close any other copy of HaptiCS. If needed, change the PC port to **8766**, start the server and restart CS2. The phone discovers the new port automatically.
- **CS2 folder missing or GSI waiting** — In Steam, right-click CS2 and choose **Manage → Browse local files**. In HaptiCS, click **Browse**, select that same folder and click **Regenerate**. Fully close CS2, reopen it and join a match.
- **No vibration** — Tap **Test Vibration** on the phone. Check vibration settings and Do Not Disturb. If it only stops when the screen locks, allow HaptiCS to run in the background.

To remove the CS2 setup, click **Remove** on the PC and restart CS2. Leave **Install on start** unchecked if you run HaptiCS again.
