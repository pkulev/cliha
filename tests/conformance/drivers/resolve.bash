# Layer 2 driver: resolve.bash SCRIPT PREFIX < cases > answers
#
# Each input line is "id<US>incomplete<US>word...". Each output line is
# "id<US>kind<US>value...".
# shellcheck shell=bash disable=SC1090,SC2154

source "$1"
declare -n kind="$2_kind" vals="$2_vals"

while IFS= read -r line; do
    IFS=$'\x1f' read -r -a parts <<<"$line"
    "$2_resolve" "${parts[1]-}" "${parts[@]:2}"
    out=${parts[0]}$'\x1f'$kind
    for value in "${vals[@]}"; do
        out+=$'\x1f'$value
    done
    printf '%s\n' "$out"
done
