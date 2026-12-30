case $- in *i*) ;; *) return ;; esac
HISTSIZE=5000 HISTFILESIZE=20000 HISTCONTROL=ignoreboth
shopt -s histappend checkwinsize globstar
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) export PATH="$HOME/.local/bin:$PATH" ;; esac
# noyau du Pi 5 en pages de 16 Ko : Claude Code utilise le ripgrep du système
export EDITOR=nano USE_BUILTIN_RIPGREP=0
PS1='\[\e[96m\]┌[\[\e[95m\]\u\[\e[96m\]@\[\e[95m\]\h\[\e[96m\]] \[\e[0m\]\w\n\[\e[96m\]└▶\[\e[0m\] '
alias ls='ls --color=auto' ll='ls -lah' grep='grep --color=auto' ..='cd ..' ...='cd ../..'
alias c=clear maj='cyber update' ipl='ip -br -c addr' ports='sudo ss -tulpn' moi='cyber run ip-publique' ia='cyber code'
extrais() { case "$1" in *.zip) unzip "$1" ;; *) tar xf "$1" ;; esac; }
[ -f /usr/share/bash-completion/bash_completion ] && . /usr/share/bash-completion/bash_completion
[ -f /usr/share/doc/fzf/examples/key-bindings.bash ] && . /usr/share/doc/fzf/examples/key-bindings.bash
if [ -z "$CYBER_QUIET" ] && [ "$SHLVL" -le 2 ]; then
  printf '\e[96m▌\e[95mCYBEROS\e[0m  tape \e[96mcyber\e[0m pour toutes les commandes, \e[96mia\e[0m pour Claude Code\n\n'
fi
