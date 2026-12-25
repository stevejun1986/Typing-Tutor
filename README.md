# Typing Fun

A first typing game for young children. One Python file, full screen, no internet needed.

## Install (Linux Mint, Ubuntu, Debian)

```bash
sudo apt install python3-tk espeak-ng alsa-utils
```

`espeak-ng` (voice) and `alsa-utils` (sounds) are optional.

```bash
python3 typing_fun.py --install
```

That adds it to the applications menu. Keep the file where it is afterwards, or run `--install` again.
To play straight away: `python3 typing_fun.py`

## Activities

1. **Letters** - 14 levels, starting with F and J and working up to the whole alphabet
2. **Words** - 8 levels of words with pictures, then short sentences
3. **My Name** - practice typing your own name
4. **Play!** - every key shows up huge, nothing is wrong

Ten stars finish a level. After a wrong key, or about 4 seconds, the right key lights up.

## For grown-ups

| Key | Where | What it does |
|---|---|---|
| Ctrl+Q | anywhere | Quit |
| Esc | anywhere | Back to the menu |
| P | menu | Players (up to 6) |
| N | menu / players | Fix the name / add a player |
| R | menu | Progress report |

Options: `--window`, `--quiet`, and `--reset` (clears all players, keeping a `.bak` copy).

Progress is saved in `~/.local/share/typing_fun.json`. Copy that file to move it to another computer.

## Changing the words

Edit `WORD_LEVELS` and `SENTENCES` near the top of `typing_fun.py`.
Each word needs a picture of the same name in `PICTURES`.

## License

Copyright (C) 2026 stevejun1986

Free software under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
