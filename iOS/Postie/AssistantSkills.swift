import EventKit
import SwiftUI

/// Only device operations need app UI. Service setup stays in the conversation.
enum DeviceAction: String, Codable { case confirm, agenda, reminder }

struct AssistantAction {
    let skill: DeviceAction
    let id = UUID()
    let question: String
    let detail: String
    let button: String
    var resume: String?
    var title: String?
    var due: Date?

    init?(_ reply: Reply, question: String) {
        guard let skill = reply.skill, !question.isEmpty else { return nil }
        self.skill = skill
        self.question = question
        switch skill {
        case .confirm:
            guard let token = reply.resume, !token.isEmpty,
                let label = reply.button, !label.isEmpty,
                let message = reply.detail, !message.isEmpty
            else { return nil }
            resume = token
            button = label
            detail = message
        case .agenda:
            button = "Use Apple Calendar"
            detail = "Allow Calendar access to plan the next 24 hours and flag meetings ten minutes ahead."
        case .reminder:
            guard let title = reply.title, let value = reply.due,
                let date = ISO8601DateFormatter().date(from: value)
            else { return nil }
            self.title = title
            due = date
            button = "Save to Reminders"
            detail = "\(title) · \(date.formatted(date: .abbreviated, time: .shortened))"
        }
    }
}

struct SkillCard: View {
    @ObservedObject var bot: Companion
    let action: AssistantAction
    var body: some View {
        VStack(spacing: 8) {
            Text(action.detail)
                .font(.callout).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 16) {
                Button("Cancel") { bot.dismissAction() }.buttonStyle(.borderless)
                Button(action.button) { bot.useSkill(action) }
                    .buttonStyle(.borderedProminent).tint(Color(rgb: 0x267259))
            }
        }
        .foregroundStyle(Color.ink)
        .padding(12)
        .frame(maxWidth: 460)
        .background(.white.opacity(0.96), in: RoundedRectangle(cornerRadius: 20))
    }
}

struct Appointment {
    let id: String
    let start: Date
    let title: String
    var description: String {
        let format = ISO8601DateFormatter()
        format.timeZone = .current
        return "\(format.string(from: start)) \(title.prefix(220))"
    }
}

/// EventKit owns the user's schedule. Keep the short list fresh while the app is in use.
@MainActor
final class DayPlan {
    private let store = EKEventStore()
    private var lastRead = Date.distantPast
    private var events: [Appointment]?
    private var announced = Set<String>()
    private var connected: Bool {
        UserDefaults.standard.bool(forKey: "useCalendar")
            && EKEventStore.authorizationStatus(for: .event) == .fullAccess
    }

    func connect() async throws {
        guard try await store.requestFullAccessToEvents() else { throw Access.calendar }
        UserDefaults.standard.set(true, forKey: "useCalendar")
        lastRead = .distantPast
    }

    func upcoming(at now: Date = Date()) -> [Appointment]? {
        guard connected else { return nil }
        if now.timeIntervalSince(lastRead) >= 30 {
            let end = now.addingTimeInterval(86400)
            let predicate = store.predicateForEvents(withStart: now, end: end, calendars: nil)
            events = store.events(matching: predicate)
                .filter { !$0.isAllDay && $0.startDate >= now && $0.status != .canceled }
                .sorted { $0.startDate < $1.startDate }
                .prefix(12).map {
                    Appointment(
                        id: "\($0.calendarItemIdentifier)-\($0.startDate.timeIntervalSince1970)",
                        start: $0.startDate, title: $0.title ?? "Event")
                }
            announced.formIntersection(events?.map(\.id) ?? [])
            lastRead = now
        }
        return events?.filter { $0.start >= now }
    }

    static func imminent(_ events: [Appointment], at now: Date) -> Appointment? {
        events.first { (15...600).contains($0.start.timeIntervalSince(now)) }
    }

    func nextAlert() -> Appointment? {
        let now = Date()
        guard let event = Self.imminent(upcoming(at: now) ?? [], at: now), !announced.contains(event.id)
        else { return nil }
        return event
    }

    func markAnnounced(_ id: String) { announced.insert(id) }

    enum Access: LocalizedError {
        case calendar, reminders, time
        var errorDescription: String? {
            switch self {
            case .calendar:
                return "Allow Postie full Calendar access in Settings under Privacy & Security, then retry."
            case .reminders:
                return "Allow Postie access to Reminders in Settings and check that you have a default list."
            case .time: return "That time has passed. Ask for a new reminder time."
            }
        }
    }

    func save(_ action: AssistantAction) async throws {
        guard try await store.requestFullAccessToReminders(),
            let list = store.defaultCalendarForNewReminders()
        else { throw Access.reminders }
        try Task.checkCancellation()
        guard let date = action.due, date > Date.now, let title = action.title else { throw Access.time }
        let item = EKReminder(eventStore: store)
        item.calendar = list
        item.title = title
        item.dueDateComponents = Calendar.current.dateComponents(
            [.year, .month, .day, .hour, .minute, .second], from: date)
        item.addAlarm(EKAlarm(absoluteDate: date))
        try store.save(item, commit: true)
        guard store.calendarItem(withIdentifier: item.calendarItemIdentifier) != nil else {
            throw Access.reminders
        }
    }
}
