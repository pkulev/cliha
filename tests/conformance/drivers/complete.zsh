# Layer 3 driver: complete.zsh SCRIPT PROG < requests > answers
#
# Calls the function registered with compdef, with the completion builtins
# replaced by recorders. Each input line is "id<US>CURRENT<US>word...". Each
# output line is "id<US>item...", where an item is "files", "dirs",
# "compset ARGS" or "plain<RS>inserted text<RS>description".

typeset -gA registered
typeset -ga recorded words
integer -g CURRENT

compdef() { registered[$2]=$1 }

# compadd [-U] [-V group] [-P prefix] -a ARRAY
compadd() {
    local front= array=
    while (( $# )); do
        case $1 in
            (-P) front=$2; shift ;;
            (-a) array=$2; shift ;;
            (-V) shift ;;
        esac
        shift
    done
    local value
    for value in "${(@P)array}"; do
        recorded+=("plain"$'\x1e'"$front$value"$'\x1e')
    done
}

# _describe -V group ARRAY [compadd options]
_describe() {
    local front= array=$3
    shift 3
    while (( $# )); do
        [[ $1 == -P ]] && front=$2
        shift
    done
    local item value
    for item in "${(@P)array}"; do
        # Split at the first colon that is not escaped.
        item=${item//\\:/$'\x1d'}
        value=${item%%:*}
        recorded+=("plain"$'\x1e'"$front${value//$'\x1d'/:}"$'\x1e'"${${item#*:}//$'\x1d'/:}")
    done
}

_path_files() {
    [[ $1 == -/ ]] && recorded+=(dirs) || recorded+=(files)
}

compset() { recorded+=("compset $*") }

source $1

local line
local -a parts answer
while IFS= read -r line; do
    parts=("${(@ps:\x1f:)line}")
    CURRENT=$parts[2]
    words=("${(@)parts[3,-1]}")
    while (( $#words < CURRENT )); do
        words+=('')
    done
    recorded=()
    $registered[$2]
    answer=($parts[1] $recorded)
    print -r -- ${(pj:\x1f:)answer}
done
