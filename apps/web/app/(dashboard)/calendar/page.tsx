import { PageHeader } from "@/components/shell/page-header";
import { CalendarWidget } from "@/components/widgets/calendar/calendar-widget";

export default function CalendarPage() {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-5">
      <PageHeader
        title="Calendar"
        description="Mirrored from Google Calendar, read-only, polled every 5 minutes."
      />
      <CalendarWidget days={7} title="Next 7 days" limit={40} />
    </div>
  );
}
