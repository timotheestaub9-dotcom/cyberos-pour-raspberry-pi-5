# sur l'écran du deck : on ouvre le bureau (Ctrl+Alt+F2 donne une console de secours)
if [ "$(tty)" = /dev/tty1 ] && [ -z "$WAYLAND_DISPLAY" ]; then exec cyber-session; fi
[ -f ~/.bashrc ] && . ~/.bashrc
