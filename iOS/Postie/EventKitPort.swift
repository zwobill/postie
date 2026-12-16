import EventKit
import Foundation

enum DeviceOperation: String, Codable, CaseIterable { case agenda, reminder }
enum DeviceOutcome: String, Encodable { case ok, failed, unknown }

struct DeviceCommand: Decodable {
    let id: String
    let operation: DeviceOperation
    var title: String?
    var due: String?
}

struct Appointment: Encodable {
    let id: String
    let start: String
    let title: String
    var location: String?
}

@MainActor
protocol DevicePort {
    func snapshot(refresh: Bool) -> [Appointment]?
    func execute(_ command: DeviceCommand) async -> (DeviceOutcome, String?)
}

/// OS I/O only. Only an explicit command from Home can trigger permission or a write.
@MainActor
final class EventKitPort: DevicePort {
    private let store = EKEventStore()
    private var lastRead = Date.distantPast
    private var events: [EKEvent] = []

    private var connected: Bool {
        UserDefaults.standard.bool(forKey: "useCalendar")
            && EKEventStore.authorizationStatus(for: .event) == .fullAccess
    }

    func snapshot(refresh: Bool) -> [Appointment]? {
        guard connected else { return nil }
        let now = Date()
        if refresh || now.timeIntervalSince(lastRead) >= 30 {
            let local = Calendar.current
            guard let end = local.date(byAdding: .day, value: 2, to: local.startOfDay(for: now)) else { return nil }
            let predicate = store.predicateForEvents(withStart: now, end: end, calendars: nil)
            events = store.events(matching: predicate)
                .filter { !$0.isAllDay && $0.status != .canceled }
                .sorted { $0.startDate < $1.startDate }
            lastRead = now
        }
        let format = ISO8601DateFormatter()
        format.timeZone = .current
        return events.filter { $0.startDate >= now }.prefix(12).map {
            Appointment(
                id: "\($0.calendarItemIdentifier)-\($0.startDate.timeIntervalSince1970)-\($0.lastModifiedDate?.timeIntervalSince1970 ?? 0)",
                start: format.string(from: $0.startDate), title: String(($0.title ?? "Event").prefix(220)),
                location: $0.location.map { String($0.prefix(220)) })
        }
    }

    func execute(_ command: DeviceCommand) async -> (DeviceOutcome, String?) {
        do {
            switch command.operation {
            case .agenda:
                guard try await store.requestFullAccessToEvents(), !Task.isCancelled else { return (.failed, nil) }
                UserDefaults.standard.set(true, forKey: "useCalendar")
                lastRead = .distantPast
                return (.ok, nil)
            case .reminder:
                guard let title = command.title, let due = command.due,
                    let date = ISO8601DateFormatter().date(from: due),
                    try await store.requestFullAccessToReminders(),
                    let list = store.defaultCalendarForNewReminders(),
                    !Task.isCancelled, date > Date.now
                else { return (.failed, nil) }
                let item = EKReminder(eventStore: store)
                item.calendar = list
                item.title = title
                let components = Calendar(identifier: .gregorian).dateComponents(in: .current, from: date)
                item.startDateComponents = components
                item.dueDateComponents = components
                item.addAlarm(EKAlarm(absoluteDate: date))
                do { try store.save(item, commit: true) } catch { return (.unknown, nil) }
                guard let saved = store.calendarItem(withIdentifier: item.calendarItemIdentifier) as? EKReminder,
                    saved.title == title, saved.alarms?.contains(where: { $0.absoluteDate == date }) == true
                else { return (.unknown, nil) }
                return (.ok, saved.calendarItemIdentifier)
            }
        } catch { return (.failed, nil) }
    }
}
