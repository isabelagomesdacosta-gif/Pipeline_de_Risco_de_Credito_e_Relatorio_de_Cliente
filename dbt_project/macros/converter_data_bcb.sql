{% macro converter_data_bcb(coluna) -%}
    {# Exige DD/MM/AAAA e deixa o PostgreSQL validar o calendário. #}
    cast(
        case
            when nullif(btrim({{ coluna }}), '') is null then null
            when btrim({{ coluna }}) ~ '^[0-9]{2}/[0-9]{2}/[0-9]{4}$'
                then split_part(btrim({{ coluna }}), '/', 3) || '-'
                    || split_part(btrim({{ coluna }}), '/', 2) || '-'
                    || split_part(btrim({{ coluna }}), '/', 1)
            -- O prefixo impede aceitar silenciosamente outro formato de data.
            else 'data_bcb_invalida:' || {{ coluna }}
        end as date
    )
{%- endmacro %}
