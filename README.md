# system tools

A few things I use on Arch and Hyprland. I wanted to change the volume, switch monitors and find stuff I'd copied without reaching for the mouse.

![Picking tools in the terminal installer](preview.png)

```sh
git clone https://github.com/meanybeany420/system-tools.git
cd system-tools
./install.sh --tui
```

Pick what you want with `Space`. `Enter` shows the files first. `y` installs them.

You'll need Python 3.10+ with curses. The menu leaves packages alone. **Running `./install.sh` without flags starts a full Arch upgrade.**

[Setup and shortcuts](SETUP.md) · [MIT](LICENSE)
