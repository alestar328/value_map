-- T7 · Noticias de prensa local clasificadas.
--
-- Solo metadatos: titular, enlace, fecha y lugar (barrio). Nunca el texto del
-- artículo ni direcciones exactas. Los sucesos se agregan después por barrio y
-- mes en `indicators` (bloques "seguridad" y "ocupaciones").

create table news_items (
    id               bigint generated always as identity primary key,
    source_id        bigint not null references sources (id),
    city_code        text not null references cities (code),
    url              text not null unique,
    title            text not null,
    published_at     timestamptz not null,
    -- Tipo de suceso; 'no_suceso' marca la noticia como ya revisada.
    event_type       text not null check (event_type in (
                         'no_suceso', 'robo_violencia', 'robo_fuerza', 'hurto',
                         'agresion', 'homicidio', 'agresion_sexual', 'drogas',
                         'vandalismo', 'okupacion', 'otro_suceso')),
    -- Dónde pasó: en un barrio concreto, en la ciudad sin barrio claro, o fuera.
    place_level      text not null check (place_level in ('barrio', 'ciudad', 'fuera')),
    neighbourhood_id bigint references neighbourhoods (id) on delete set null,
    occurred_on      date not null,
    classifier       text not null,
    classified_at    timestamptz not null default now(),
    -- Si se borra un barrio (p. ej. al cambiar a los oficiales de Sabadell) la
    -- noticia se queda con place_level 'barrio' y sin barrio: hay que reasignarla.
    check (neighbourhood_id is null or place_level = 'barrio')
);

create index news_items_barrio_idx on news_items (neighbourhood_id, event_type, occurred_on);

alter table news_items enable row level security;
