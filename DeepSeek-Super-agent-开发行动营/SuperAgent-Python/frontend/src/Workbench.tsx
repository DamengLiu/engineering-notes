import { useState } from 'react';
import { Chat } from './Chat';
import { TaskForm, type Transfer } from './TaskForm';

export function Workbench({ openTask }: { openTask: (id: string) => void }) {
  const [transfer, setTransfer] = useState<Transfer>();
  return (
    <>
      <Chat onTask={setTransfer} openTask={openTask} />
      {transfer && (
        <TaskForm
          initial={transfer.draft}
          source={transfer.source}
          answer={transfer.answer}
          close={() => setTransfer(undefined)}
          onCreated={openTask}
        />
      )}
    </>
  );
}
