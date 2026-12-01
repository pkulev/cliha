# Layer 3 driver: complete.bash SCRIPT PROG < requests > answers
#
# Calls the function registered with "complete" the way bash does. Each input
# line is "id<US>COMP_CWORD<US>word...". Each output line is
# "id<US>compopt arguments<US>COMPREPLY item...".
# shellcheck shell=bash disable=SC1090

source "$1"

# compopt only works while readline is completing; record what it is asked.
compopt() { compopt_args+=" $*"; }

[[ $(complete -p "$2") =~ -F\ ([^ ]+) ]] || exit 1
handler=${BASH_REMATCH[1]}

while IFS= read -r line; do
    IFS=$'\x1f' read -r -a parts <<<"$line"
    COMP_CWORD=${parts[1]}
    COMP_WORDS=("${parts[@]:2}")
    while ((${#COMP_WORDS[@]} <= COMP_CWORD)); do
        COMP_WORDS+=('')
    done
    COMP_LINE=${COMP_WORDS[*]}
    COMP_POINT=${#COMP_LINE}
    COMPREPLY=()
    compopt_args=

    "$handler" "$2" "${COMP_WORDS[COMP_CWORD]}" "${COMP_WORDS[COMP_CWORD - 1]}"

    out=${parts[0]}$'\x1f'${compopt_args# }
    for value in "${COMPREPLY[@]}"; do
        out+=$'\x1f'$value
    done
    printf '%s\n' "$out"
done
