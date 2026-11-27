-- T8 · Nota por barrio.
--
-- La nota de un barrio es la media de las notas de los hexágonos que lo tocan,
-- ponderada por la superficie que cada hexágono tiene dentro del barrio. Así un
-- barrio más pequeño que un hexágono (el Raval d'Amàlia) también tiene nota.

create table neighbourhood_scores (
    neighbourhood_id bigint not null references neighbourhoods (id) on delete cascade,
    period           date not null
                     check (period = date_trunc('month', period)::date),
    block            text not null check (block in (
                         'total', 'seguridad', 'ruido', 'trafico', 'servicios',
                         'entorno', 'dinamica', 'ocupaciones')),
    score            numeric(5, 2) not null check (score between 0 and 100),
    confidence       text not null check (confidence in ('alta', 'media', 'baja')),
    weights_version  text not null,
    computed_at      timestamptz not null default now(),
    primary key (neighbourhood_id, period, block)
);

alter table neighbourhood_scores enable row level security;
