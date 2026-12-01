# cliha runtime for zsh. Implements spec/behaviour.md over the tables written
# by the emitter. "_cliha_PROG" is replaced with a per-program prefix.
#
# Nothing below starts a process, except _cliha_PROG_defer, which asks the
# application itself through Click's completion protocol.

# _cliha_PROG_resolve INCOMPLETE [WORD...]
#
# Sets _cliha_PROG_kind to cand, files, dirs, defer or none, and
# _cliha_PROG_vals and _cliha_PROG_helps to the candidates and their help.
_cliha_PROG_resolve() {
    emulate -L zsh

    local inc=$1
    shift
    local -a words tail
    words=("$@")
    tail=("$@")
    integer n=$# i=0 node=1 pos=0 raw=0 nargs=0 child=0 j=0 end=0
    local w name e p key seen=' '

    typeset -g _cliha_PROG_kind=none
    typeset -ga _cliha_PROG_vals _cliha_PROG_helps
    _cliha_PROG_vals=()
    _cliha_PROG_helps=()

    # R1
    if [[ $_cliha_PROG_nf[1] == *x* ]]; then
        _cliha_PROG_kind=defer
        return 0
    fi

    # The walk: R2-R10.
    while (( i < n )); do
        (( i += 1 ))
        w=$words[i]

        if (( ! raw )); then
            # R2
            if [[ $w == -- ]]; then
                raw=1
                continue
            fi

            if [[ $w == -?* ]]; then
                name=${w%%\=*}
                key="$node $name"
                e=${_cliha_PROG_opt[$key]-}

                if [[ $w == *\=* ]]; then
                    # R5
                    if [[ $e == v*:1 && ${#name} -gt 2 ]]; then
                        p=${e#v}
                        seen+="${p%:*} "
                        continue
                    fi
                    # R6
                    _cliha_PROG_kind=defer
                    return 0
                fi

                case $e in
                    (f*)
                        # R3
                        seen+="${e#f} "
                        continue
                        ;;
                    (v*)
                        # R4
                        p=${e#v}
                        nargs=${p#*:}
                        if (( n - i < nargs )); then
                            break
                        fi
                        (( i += nargs ))
                        seen+="${p%:*} "
                        continue
                        ;;
                    (*)
                        # R6
                        _cliha_PROG_kind=defer
                        return 0
                        ;;
                esac
            fi
        fi

        if [[ $_cliha_PROG_nf[node] == *g* ]]; then
            key="$node $w"
            child=${_cliha_PROG_sub[$key]-0}
            if (( ! child )); then
                # R9
                if [[ $_cliha_PROG_nf[node] == *d* ]]; then
                    _cliha_PROG_kind=defer
                    return 0
                fi
                # R8
                break
            fi
            # R1
            if [[ $_cliha_PROG_nf[child] == *x* ]]; then
                _cliha_PROG_kind=defer
                return 0
            fi
            # R7
            node=$child seen=' ' pos=0 raw=0
        else
            # R10
            (( pos += 1 ))
        fi
    done

    # R11
    if [[ $inc == '=' ]]; then
        inc=
    elif [[ $inc == -*\=* ]]; then
        tail+=("${inc%%\=*}")
        inc=${inc#*\=}
    fi

    local target=
    integer ddash=0
    if (( ${tail[(I)--]} )); then
        ddash=1
    fi

    # R12
    if (( ddash )) || [[ $inc != -* ]]; then
        # R13, R14
        integer t=$#tail maxn=$_cliha_PROG_nm[node] d=0 nearest=0 reachn=0
        local reach=
        if (( maxn > t )); then
            maxn=$t
        fi
        while (( d < maxn )); do
            w=$tail[t-d]
            if [[ $w == -* ]]; then
                key="$node $w"
                e=${_cliha_PROG_opt[$key]-}
                nargs=0 p=
                case $e in
                    (i)
                        _cliha_PROG_kind=defer
                        return 0
                        ;;
                    (v*)
                        p=${e#v}
                        nargs=${p#*:}
                        p=${p%:*}
                        ;;
                esac
                if (( ! nearest )); then
                    nearest=1
                    if (( nargs > d )); then
                        reach=$p reachn=$nargs
                    fi
                elif (( nargs > d )) || { [[ -n $reach ]] && (( d < reachn )) }; then
                    _cliha_PROG_kind=defer
                    return 0
                fi
            fi
            (( d += 1 ))
        done
        target=$reach

        # R15, R16
        if [[ -z $target && $_cliha_PROG_nf[node] != *g* ]]; then
            integer total=0
            j=$_cliha_PROG_as[node] end=$_cliha_PROG_as[node+1]
            while (( j < end )); do
                nargs=$_cliha_PROG_an[j]
                if (( nargs < 0 )); then
                    target=$_cliha_PROG_ap[j]
                    break
                fi
                if (( pos < total + nargs )); then
                    if (( nargs > 1 && pos > total )); then
                        _cliha_PROG_kind=defer
                        return 0
                    fi
                    target=$_cliha_PROG_ap[j]
                    break
                fi
                (( total += nargs, j += 1 ))
            done
        fi
    fi

    # R20-R25
    if [[ -n $target ]]; then
        case $_cliha_PROG_pf[target] in
            (f) _cliha_PROG_kind=files ;;
            (d) _cliha_PROG_kind=dirs ;;
            (x) _cliha_PROG_kind=defer ;;
            (c*)
                key=$inc
                if [[ $_cliha_PROG_pf[target] == ci ]]; then
                    # R21
                    if [[ $inc == *[^[:ascii:]]* ]]; then
                        _cliha_PROG_kind=defer
                        return 0
                    fi
                    _cliha_PROG_lower "$inc"
                    key=$_cliha_PROG_low
                fi
                j=$_cliha_PROG_vs[target] end=$_cliha_PROG_vs[target+1]
                while (( j < end )); do
                    if [[ $_cliha_PROG_vk[j] == "$key"* ]]; then
                        _cliha_PROG_vals+=("$_cliha_PROG_vv[j]")
                        _cliha_PROG_helps+=('')
                    fi
                    (( j += 1 ))
                done
                ;;
        esac
        if (( $#_cliha_PROG_vals )); then
            _cliha_PROG_kind=cand
        fi
        return 0
    fi

    # R18
    if [[ $_cliha_PROG_nf[node] == *d* && $inc != -* ]]; then
        _cliha_PROG_kind=defer
        return 0
    fi

    # R17
    j=$_cliha_PROG_cs[node] end=$_cliha_PROG_cs[node+1]
    while (( j < end )); do
        if [[ $_cliha_PROG_cn[j] == "$inc"* ]]; then
            _cliha_PROG_vals+=("$_cliha_PROG_cn[j]")
            _cliha_PROG_helps+=("$_cliha_PROG_ch[j]")
        fi
        (( j += 1 ))
    done

    # R19
    if [[ $inc == -* ]]; then
        j=$_cliha_PROG_os[node] end=$_cliha_PROG_os[node+1]
        while (( j < end )); do
            if [[ $_cliha_PROG_on[j] == "$inc"* && $seen != *" $_cliha_PROG_op[j] "* ]]; then
                _cliha_PROG_vals+=("$_cliha_PROG_on[j]")
                _cliha_PROG_helps+=("$_cliha_PROG_oh[j]")
            fi
            (( j += 1 ))
        done
    fi

    if (( $#_cliha_PROG_vals )); then
        _cliha_PROG_kind=cand
    fi
    return 0
}

# Lowercase ASCII the way Python does, whatever the locale of the session.
_cliha_PROG_lower() {
    local LC_ALL=C
    typeset -g _cliha_PROG_low=${(L)1}
}

# Ask the application, as Click's own completion script does.
_cliha_PROG_defer() {
    local -a completions completions_with_descriptions response
    local cmd=${_cliha_PROG_cmd:-$_cliha_PROG_name} type key descr

    if [[ $cmd == */* ]]; then
        [[ -x $cmd ]] || return 1
    elif (( ! $+commands[$cmd] )); then
        return 1
    fi

    response=("${(@f)$(env COMP_WORDS="${words[*]}" COMP_CWORD=$((CURRENT-1)) \
        "$_cliha_PROG_var=zsh_complete" "$cmd")}")

    for type key descr in ${response}; do
        if [[ $type == plain ]]; then
            if [[ $descr == _ ]]; then
                completions+=("$key")
            else
                completions_with_descriptions+=("$key":"$descr")
            fi
        elif [[ $type == dir ]]; then
            _path_files -/
        elif [[ $type == file ]]; then
            _path_files -f
        fi
    done

    if [[ -n $completions_with_descriptions ]]; then
        _describe -V unsorted completions_with_descriptions -U
    fi
    if [[ -n $completions ]]; then
        compadd -U -V unsorted -a completions
    fi
}

# The completion function registered with zsh.
_cliha_PROG_complete() {
    # G2
    if [[ "${words[*]}" == *[\'\"\\]* ]]; then
        _cliha_PROG_defer
        return
    fi

    # G1
    local -a w completions completions_with_descriptions
    integer k
    w=(${words:#})
    _cliha_PROG_resolve "${w[CURRENT]-}" "${(@)w[2,CURRENT-1]}"

    # G3: a value typed as "--name=value" keeps "--name=" in front.
    local -a front
    if [[ ${w[CURRENT]-} == -*\=* ]]; then
        front=(-P "${w[CURRENT]%%\=*}=")
    fi

    case $_cliha_PROG_kind in
        (cand)
            for (( k = 1; k <= $#_cliha_PROG_vals; k++ )); do
                if [[ -n $_cliha_PROG_helps[k] ]]; then
                    completions_with_descriptions+=("${_cliha_PROG_vals[k]//:/\\:}:$_cliha_PROG_helps[k]")
                else
                    completions+=("$_cliha_PROG_vals[k]")
                fi
            done
            if (( $#completions_with_descriptions )); then
                _describe -V unsorted completions_with_descriptions -U $front
            fi
            if (( $#completions )); then
                compadd -U -V unsorted $front -a completions
            fi
            ;;
        (files)
            (( $#front )) && compset -P 1 '*='
            _path_files -f
            ;;
        (dirs)
            (( $#front )) && compset -P 1 '*='
            _path_files -/
            ;;
        (defer) _cliha_PROG_defer ;;
    esac
}
