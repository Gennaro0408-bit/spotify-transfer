#!/bin/zsh
cd "$(dirname "$0")"
python3 spotify_transfer.py
echo
read "?Premi Invio per chiudere"
