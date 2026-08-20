import { PageHeader } from "@/components/shell/page-header";
import { TasksWidget } from "@/components/widgets/tasks/tasks-widget";

export default function TasksPage() {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-5">
      <PageHeader
        title="Tasks"
        description="Manual capture — the agent's second signal source after the calendar."
      />
      <TasksWidget title="All tasks" />
    </div>
  );
}
