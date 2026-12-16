// Apple Maps lookup on the Home Mac. No speaker or location permission required.
import Foundation
import MapKit

struct Trip: Decodable {
    let origin, destination, mode: String
    let arriveBy: TimeInterval
}

struct Estimate: Encodable {
    let origin, destination: String
    let seconds: TimeInterval
}

func resolve(_ text: String) async throws -> MKMapItem {
    let request = MKLocalSearch.Request()
    request.naturalLanguageQuery = text
    let items = try await MKLocalSearch(request: request).start().mapItems
    if items.count == 1 { return items[0] }
    let name = text.split(separator: ",").first.map(String.init) ?? text
    let exact = items.filter { $0.name?.localizedCaseInsensitiveCompare(name) == .orderedSame }
    guard exact.count == 1 else { throw CocoaError(.fileReadUnknown) }
    return exact[0]
}

do {
    let trip = try JSONDecoder().decode(Trip.self, from: FileHandle.standardInput.readDataToEndOfFile())
    let directions = MKDirections.Request()
    let source = try await resolve(trip.origin)
    let destination = try await resolve(trip.destination)
    directions.source = source
    directions.destination = destination
    directions.arrivalDate = Date(timeIntervalSince1970: trip.arriveBy)
    directions.transportType = trip.mode == "walking" ? .walking : .automobile
    let response = try await MKDirections(request: directions).calculateETA()
    let result = Estimate(origin: source.name ?? trip.origin, destination: destination.name ?? trip.destination,
                          seconds: response.expectedTravelTime)
    FileHandle.standardOutput.write(try JSONEncoder().encode(result))
} catch {
    exit(1)
}
