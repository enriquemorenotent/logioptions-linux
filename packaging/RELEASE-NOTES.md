LogiOptions 0.1.10 is a maintenance release for Ubuntu 26.04 amd64 with GNOME 50.

- Battery and connection status keep updating when Actions Ring is unavailable, including before the first logout after installation.
- Hardware CLI commands share receiver access with the background service. The listener yields while a command runs and can resume afterward.
- Upgrades back up recognized source-installed extensions so GNOME can load the packaged version. If you have a customized copy, App settings explains how to switch to the packaged version.

If you use the signed APT repository, upgrade with:

```sh
sudo apt update
sudo apt install --only-upgrade logioptions-linux
```

Reopen LogiOptions after upgrading. If you previously installed the extension from source, log out and back in after reopening the app to load the packaged copy.
