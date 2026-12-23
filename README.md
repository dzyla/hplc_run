# hplc_run: an Agilent 1260 HPLC through a Raspberry Pi

Agilent 1260 (ChemStation C.01.04 on a Windows 7 PC) reached through a Raspberry Pi 4.

**Status: reading, creating methods, the line wash and single injections work on the instrument, with data copied and
plotted. No column has been used yet. Test status of each part: `CHANGELOG.md`.**

| File | What is in it |
|---|---|
| `README.md` | this file: the link, setup, faults, security |
| `REMOTE-DESKTOP.md` | how to open the PC's desktop from your computer |
| `CLAUDE.md` | rules and facts for AI agents working on this system |
| `APPLICATIONS.md` | experiments this HPLC can do for protein work |
| `EXPERIMENTS.md` | samples x measurements x timing, scan methods named by wavelength |
| `KINETICS.md` | refolding, unfolding and aggregation series |
| `NEXT.md` | where the last session stopped and what to do next |
| `HPLC-quick-guide.pdf` | two pages to print and keep at the instrument |
| `RUNBOOK.md` | daily use: start, check, run, stop, shut down |
| `REFERENCE.md` | commands, macros, Python functions, every readable field |
| `REPORT-2026-12-23.md` | instrument state, health and method on that day |
| `tools/hplc_health.py` | read-only health and method report |
| `tools/make_methods.py` | creates the SEC methods in ChemStation and checks them from disk |
| `tools/hplc_run.py` | runs a list of vials, or one vial over time, with waits, warm-up and wash |
| `tools/pressure_test.py` | measures the tubing, to calculate the pressure on the column |
| `tools/plot_run.py` | plots a run: traces, absorbance and emission spectrum |
| `macros/copy_data.bat`, `list_data.bat`, `list_methods.bat` | copy the newest run to the Pi, list runs |
| `macros/pc_health.bat` | read-only health check of the Windows PC |
| `tools/experiment.py` | combines vials, measurements and timing; can pick the emission wavelength from an excitation scan |
| `tools/kinetics.py` | compares a series of injections, with fits |
| `tools/make_quickstart.py` | makes the printed guide |
| `tests/run_tests.py` | 29 checks in the simulator; run by GitHub on every push |
| `tools/purge.py` | washes the solvent line with the purge valve open |
| `METHODS.md` | the SEC methods, column limits, scheduler and time course |
| `tools/hplc_gate.py` | sends one query or command |
| `tools/fake_chemstation.py` | stand-in for ChemStation, to test without the instrument |
| `macros/hplc_talk.mac` | the ChemStation side of the link |
| `pi-setup/` | cable, firewall and Samba setup for the Pi |
| `CHANGELOG.md` | what was changed and why |

## The link
```
you -- Tailscale -- Pi (wlan0) eth0 192.168.77.1 --cable-- 192.168.77.2 Windows 7 PC (ChemStation) -- HPLC modules
```
The Pi is not wired to the HPLC. It talks to ChemStation through two files in a shared folder:

1. The Pi writes `<number> <command>` to `/srv/hplc/comm/cmd` (on the PC: `Z:\comm\cmd`).
2. The macro `hplc_talk.mac` reads it about twice a second. If the number is higher than the last one, it runs the command.
3. ChemStation writes `ACK`, the answer and `DONE` (or `ERROR`) to `/srv/hplc/comm/reply`, in UTF-16.

There is one command file, so **use one program at a time**. Two at once overwrite each other's commands.

## Setup
Pi (Raspberry Pi OS / Debian). The rest of the documentation assumes the tools are in `~/hplc-gate`:
```
git clone https://github.com/dzyla/hplc_run.git
mkdir -p ~/hplc-gate && cp hplc_run/tools/*.py ~/hplc-gate/
python3 -m venv ~/hplc-gate/venv
~/hplc-gate/venv/bin/pip install pychemstation==0.10.13 matplotlib
sudo bash hplc_run/pi-setup/hplc-net.sh        # read it first: it replaces /etc/samba/smb.conf
sudo smbpasswd -a hplc                         # the password the PC uses for the share
cp hplc_run/macros/* /srv/hplc/macros/    # log out and in first, for the new group
```
The share needs `oplocks = no` and `level2 oplocks = no` under `[hplc]` (the script writes them). Without them Windows
keeps reading a cached `cmd` and never sees commands from the Pi.

PC:
1. Network port to the Pi: 192.168.77.2, mask 255.255.255.0, no gateway, no DNS. Do not touch the HPLC's connection.
2. `net use Z: \\192.168.77.1\hplc /user:hplc /persistent:yes`
3. ChemStation command line: `macro "Z:\macros\hplc_talk.mac"`, then `HPLCTalk_Run`.
   To load it with ChemStation, put both lines in `user.mac` in `C:\Chem32\CORE\` (not tested here).
4. Remote Desktop: see `REMOTE-DESKTOP.md`.

## Faults
| What you see | Cause and fix |
|---|---|
| Syntax error when loading the macro | The file must end with a complete CRLF after the last `EndMacro`. A lone CR there caused this on 2026-12-23. Use straight quotes around the path. |
| `cmd` and `reply` exist, but no answers | Windows is reading a cached `cmd`. Check the two `oplocks` lines above. |
| `comm` is empty | `HPLCTalk_Run` has not been run. |
| "No answer from ChemStation" | Look at the ChemStation screen for a dialog or error. Check `Z:` opens in Explorer, then `HPLCTalk_Run` again. |
| "Cannot terminate CP while it is busy" | The loop is still running. Send `Exit` from the Pi first (see RUNBOOK). |
| Z: is gone | Samba runs only while the cable is up. `systemctl status smbd`, `ping 192.168.77.2`. |
| Error 41276 | The name does not exist in ChemStation. |
| Error 40989 | Wrong type: write registers without quotes, `RCPMP1Status[1]`, not `"RCPMP1Status[1]"`. |
| Settings read back wrong, or a saved method keeps old values | ChemStation edits a copy. Run `UploadRCMethod PMP1` after loading and before reading, and `DownloadRCMethod PMP1` after editing and before `SaveMethod` (also DAD1, FLD1, ALS1, THM1). |
| `SaveMethod` never answers | A "parameter mismatch" box is open on the PC. Click OK. |
| "Access denied" when setting the vial | The Sample Info table is protected. Set the vial in a sequence row instead. |
| Error 16420 | The register has no such field. List them with `hplc_health.py --fields PMP`. |

After an error, `hplc_gate.py text '_ErrMsg$'` shows ChemStation's own message.

## Security
- The macro runs **any** command found in `cmd`. Whoever can write there controls ChemStation.
- Windows 7 gets no security updates, so keep it on the private cable. Do not enable IP forwarding or
  `tailscale up --advertise-routes` on the Pi.
- A NetworkManager hook stops Samba when the cable is down, because Tailscale's firewall rule bypasses ufw.
- Your IT department may need to approve controlling a lab PC this way.

## Credits
`macros/hplc_talk.mac` comes from [pychemstation](https://gitlab.com/heingroup/device-api/pychemstation) (Hein lab),
which credits the Cronin Group (CC BY 4.0). Changed here: the file paths, a header line and the line endings.
