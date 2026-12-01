# Layer 2 driver: resolve.zsh SCRIPT PREFIX < cases > answers
#
# Each input line is "id<US>incomplete<US>word...". Each output line is
# "id<US>kind<US>value<RS>help...".

compdef() { : }
source $1

local prefix=$2 line out
local -a parts vals helps
integer k

while IFS= read -r line; do
    parts=("${(@ps:\x1f:)line}")
    ${prefix}_resolve "${parts[2]-}" "${(@)parts[3,-1]}"
    vals=("${(@P)${:-${prefix}_vals}}")
    helps=("${(@P)${:-${prefix}_helps}}")
    out=${parts[1]}$'\x1f'${(P)${:-${prefix}_kind}}
    for (( k = 1; k <= ${#${(P)${:-${prefix}_vals}}}; k++ )); do
        out+=$'\x1f'${vals[k]}$'\x1e'${helps[k]}
    done
    print -r -- $out
done
