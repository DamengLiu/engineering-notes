import { useState } from 'react';
import { Tasks } from './Tasks';
import { Workbench } from './Workbench';
import { PlaceholderPage } from './PlaceholderPage';

const pages = ['工作台', '任务', '工作成果', '管理'] as const;
export type Page = (typeof pages)[number];

export function App() {
  const [draft, setDraft] = useState<{ goal: string; source_session_id: string }>();
  const [page, setPage] = useState<Page>('工作台');

  return (
    <>
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark">✦</span> SuperAgent
        </div>
        <nav aria-label="主导航">
          {pages.map((item) => (
            <button
              key={item}
              className={page === item ? 'active' : ''}
              aria-current={page === item ? 'page' : undefined}
              onClick={() => {
                setDraft(undefined);
                setPage(item);
              }}
            >
              {item}
            </button>
          ))}
        </nav>
        <span className="workspace-label">企业工作空间</span>
      </header>
      {page === '工作台' ? (
        <Workbench
          onTask={(goal, id) => {
            setDraft({ goal, source_session_id: id });
            setPage('任务');
          }}
        />
      ) : page === '任务' ? (
        <Tasks initial={draft} />
      ) : (
        <PlaceholderPage page={page} />
      )}
    </>
  );
}
