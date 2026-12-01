-- 로그인한 회원의 즐겨찾기·배출 기록·퀴즈 오답·알림 설정을 계정에 저장하는 테이블
-- Supabase 대시보드 > SQL Editor 에 통째로 붙여넣고 Run 하세요. (여러 번 실행해도 안전해요)
-- 사용자 한 명당 한 행, 본인 행만 읽고 쓸 수 있어요 (Row Level Security).

create table if not exists public.user_data (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  favs       text[] not null default '{}',                 -- 즐겨찾기 품목 id
  logs       jsonb  not null default '[]',                 -- "오늘 버렸어요" 기록 [{id, cat, ts}]
  wrong      text[] not null default '{}',                 -- 퀴즈에서 틀린 품목 id
  notify     jsonb  not null default '{"recycle":true,"general":true,"food":true}',
  updated_at timestamptz not null default now()
);

alter table public.user_data enable row level security;

drop policy if exists "본인 데이터" on public.user_data;
create policy "본인 데이터" on public.user_data
  for all to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());

grant select, insert, update on public.user_data to authenticated;
