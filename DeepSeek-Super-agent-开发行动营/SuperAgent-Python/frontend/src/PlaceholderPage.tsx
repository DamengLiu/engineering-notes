import type { Page } from './App';

type Props = { page: Exclude<Page, '工作台'> };

export function PlaceholderPage({ page }: Props) {
  return (
    <main className="page">
      <h1>{page}</h1>
      {page === '管理' ? (
        <>
          <p>管理企业的工作配置，以下功能将在后续课程接入。</p>
          <div className="cards">
            {['用户', 'Agent', '模型', '用量'].map((item) => (
              <div className="card" key={item}>
                <strong>{item}</strong>
                <span>后续实现</span>
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="empty">
          <div>◇</div>
          <h2>暂无{page}</h2>
          <p>{page}功能将在后续课程接入。</p>
        </div>
      )}
    </main>
  );
}
