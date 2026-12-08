{%- assign navigation = site.data.collection_navigation -%}
{%- assign releases = site.data.collection_releases.collections -%}
{%- assign ids = navigation | concat: releases | map: 'id' | uniq -%}
{%- assign destinations = releases | concat: navigation -%}
- <span id="media-collections">Media Collections</span>
{%- for id in ids %}
  {%- assign entry = destinations | where: 'id', id | first %}
  - [{{ entry.title }}]({{ entry.homepage }})
{%- endfor %}
