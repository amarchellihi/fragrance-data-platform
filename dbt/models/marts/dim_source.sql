-- Built from the facts, not from the source files: it says what consumers can really read, even
-- when a newer batch is held back by a failed test.
select
    source_key,
    max(source_release) as current_release,
    max(source_loaded_at) as last_loaded_at,
    count(*) as odour_facts,
    count(distinct ingredient_key) as ingredients
from {{ ref('fct_ingredient_odour') }}
group by source_key
