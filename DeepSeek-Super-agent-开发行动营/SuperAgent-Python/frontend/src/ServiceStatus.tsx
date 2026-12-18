import { useEffect, useState } from 'react';

const labels = { loading: '检查中', ready: '可用', down: '不可用' };
type Status = keyof typeof labels;

export function ServiceStatus() {
  const [status, setStatus] = useState<Status>('loading');

  useEffect(() => {
    if (status !== 'loading') return;

    const controller = new AbortController();
    async function checkStatus() {
      try {
        const response = await fetch('/api/v1/health/ready', {
          cache: 'no-store',
          signal: controller.signal,
        });
        const body = await response.json();
        setStatus(response.ok && body?.data?.status === 'ready' ? 'ready' : 'down');
      } catch {
        if (!controller.signal.aborted) setStatus('down');
      }
    }

    void checkStatus();
    return () => controller.abort();
  }, [status]);

  return (
    <div className="status-card" role="status">
      <span className={`dot ${status}`} />
      <span>服务状态：{labels[status]}</span>
      <button onClick={() => setStatus('loading')} disabled={status === 'loading'}>
        重试
      </button>
    </div>
  );
}
