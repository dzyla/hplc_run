# Remote Desktop to the HPLC PC

The PC is reachable only through the Pi, so an SSH tunnel comes first. Tested on 2026-12-23 from a Windows computer.

## Every time
1. Tailscale must be connected on your computer.
2. PowerShell window 1, the tunnel. After the password it shows nothing more. Leave it open:
   ```
   ssh -N -L 3390:192.168.77.2:3389 <user>@<pi-address>
   ```
3. PowerShell window 2:
   ```
   mstsc "$HOME\hplc.rdp"
   ```
4. Log in with the Windows account in which ChemStation is running.
5. To finish, **close the Remote Desktop window. Do not sign out**: that closes ChemStation and the macro.

Connecting takes over the PC's screen; someone standing there sees the lock screen. For the first pump start and for
leaks, somebody still has to be at the instrument.

## Once, on the HPLC PC
- Computer > Properties > Remote settings > **Allow connections from computers running any version of Remote Desktop**.
  The PC lacks the 2018 CredSSP update, so newer Windows refuses its NLA login.
- The Windows account needs a password.

This setting is weaker. It is acceptable only while the PC is reachable from the Pi's private cable alone and the
connection runs through the SSH tunnel. The better long-term fix is to install the CredSSP update between experiments.

## Once, on your computer
Creates the connection file (one line):
```
'full address:s:localhost:3390','username:s:<PC-name>\<account>','enablecredsspsupport:i:0','authentication level:i:2' | Set-Content "$HOME\hplc.rdp"
```
Do not change the "Encryption Oracle Remediation" policy instead: that weakens Remote Desktop to every computer.

## Faults
| What you see | Cause and fix |
|---|---|
| "The function requested is not supported", CredSSP | The setting on the HPLC PC is not changed, or `hplc.rdp` was not used |
| "Can't connect to the remote computer" | The tunnel window is closed. `Test-NetConnection localhost -Port 3390` must say True |
| PowerShell only shows new lines | You are typing in the tunnel window. Open a second one |
| PowerShell shows `>>` | An unfinished paste. Ctrl + C, then paste again |
| Another user is signed in | Click No, or ChemStation could be closed |
