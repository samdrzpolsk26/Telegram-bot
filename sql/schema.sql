-- PostgreSQL + pgvector setup.
-- Run this as a database owner/admin user. Do not run the bot with a superuser.

create extension if not exists vector;

-- Create the runtime role without embedding a password in source control.
-- Then set LOGIN/PASSWORD outside this file or with your secret manager:
-- alter role bot_runtime with login password '<strong-password>';
do $$
begin
    if not exists (select 1 from pg_roles where rolname = 'bot_runtime') then
        create role bot_runtime;
    end if;
end
$$;

create table if not exists public.noticias (
    id serial primary key,
    url_origen varchar(512) unique not null,
    titulo_original varchar(256) not null,
    modelo_ia varchar(100),
    categoria_fija varchar(50),
    post_generado text not null,
    embedding_contenido vector(384),
    fecha_registro timestamp with time zone default current_timestamp
);

create table if not exists public.interacciones_usuarios (
    id serial primary key,
    usuario_id bigint not null,
    username varchar(100),
    mensaje_usuario text not null,
    respuesta_bot text not null,
    fecha_interaccion timestamp with time zone default current_timestamp
);

create index if not exists noticias_url_origen_idx
    on public.noticias (url_origen);

create index if not exists noticias_fecha_registro_idx
    on public.noticias (fecha_registro desc);

create index if not exists noticias_embedding_idx
    on public.noticias
    using ivfflat (embedding_contenido vector_cosine_ops)
    with (lists = 100);

create or replace function public.match_noticias(
    query_embedding vector(384),
    match_count int default 5
)
returns table (
    id int,
    url_origen varchar,
    titulo_original varchar,
    modelo_ia varchar,
    categoria_fija varchar,
    post_generado text,
    fecha_registro timestamp with time zone,
    similarity float
)
language sql
stable
as $$
    select
        n.id,
        n.url_origen,
        n.titulo_original,
        n.modelo_ia,
        n.categoria_fija,
        n.post_generado,
        n.fecha_registro,
        1 - (n.embedding_contenido <=> query_embedding) as similarity
    from public.noticias n
    where n.embedding_contenido is not null
    order by n.embedding_contenido <=> query_embedding
    limit least(greatest(match_count, 1), 10);
$$;

-- Least privilege: nothing public, only the bot runtime role.
revoke all on table public.noticias from public;
revoke all on table public.interacciones_usuarios from public;
revoke all on function public.match_noticias(vector, int) from public;

grant usage on schema public to bot_runtime;
grant select, insert on table public.noticias to bot_runtime;
grant usage, select on sequence public.noticias_id_seq to bot_runtime;
grant insert on table public.interacciones_usuarios to bot_runtime;
grant usage, select on sequence public.interacciones_usuarios_id_seq to bot_runtime;
grant execute on function public.match_noticias(vector, int) to bot_runtime;

alter table public.noticias enable row level security;
alter table public.noticias force row level security;
alter table public.interacciones_usuarios enable row level security;
alter table public.interacciones_usuarios force row level security;

drop policy if exists bot_runtime_select_noticias on public.noticias;
create policy bot_runtime_select_noticias
    on public.noticias
    for select
    to bot_runtime
    using (true);

drop policy if exists bot_runtime_insert_noticias on public.noticias;
create policy bot_runtime_insert_noticias
    on public.noticias
    for insert
    to bot_runtime
    with check (true);

drop policy if exists bot_runtime_insert_interacciones on public.interacciones_usuarios;
create policy bot_runtime_insert_interacciones
    on public.interacciones_usuarios
    for insert
    to bot_runtime
    with check (true);

-- No SELECT policy is granted for interacciones_usuarios.
-- The bot can write audit data, but cannot dump private interaction history.
