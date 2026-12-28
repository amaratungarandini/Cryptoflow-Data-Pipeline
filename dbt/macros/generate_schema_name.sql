-- By default dbt joins target schema + custom schema (e.g. staging_marts).
-- This macro uses the exact custom schema name (staging, marts) so our
-- warehouse layout stays clean and matches the project design.
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
