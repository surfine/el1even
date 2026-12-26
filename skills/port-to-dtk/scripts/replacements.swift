// What macOS 11 lacks, written with what it has. adapt.py compiles this file into the library that it puts in an app,
// and gives each symbol the name that the app looks for: it compares the demangled names without the module.
// "On11" or "ProtocolOn11" at the end of a name does not count. It keeps a type apart from the one in Apple's module.
// A type that is @frozen in Apple's framework must have the same stored properties in the same order here.
// Check a new one against the .swiftinterface file of the framework in Xcode.
#if targetEnvironment(macCatalyst)      // an app for iPhone and iPad
import UIKit
typealias PlatformColor = UIColor
extension UIColor {
    static var tertiaryLabelColor: UIColor { .tertiaryLabel }
    static var quaternaryLabelColor: UIColor { .quaternaryLabel }
}
#else
import AppKit
typealias PlatformColor = NSColor
#endif
import Combine
import Foundation
import QuartzCore
import Security
import SwiftUI

// MARK: Swift's own library

// Newer systems have ready-made versions of these for arrays of objects. macOS 11 has the general ones.
extension Array {
    @_silgen_name("$sSa034_makeUniqueAndReserveCapacityIfNotB0yyF") mutating func general1()
    @_silgen_name("$sSa16_createNewBuffer14bufferIsUnique15minimumCapacity13growForAppendySb_SiSbtF")
    mutating func general2(_ unique: Bool, _ capacity: Int, _ grow: Bool)
    @_silgen_name("$sSa37_appendElementAssumeUniqueAndCapacity_03newB0ySi_xntF")
    mutating func general3(_ count: Int, _ new: __owned Element)
}
extension ContiguousArray {
    @_silgen_name("$ss15ContiguousArrayV034_makeUniqueAndReserveCapacityIfNotD0yyF") mutating func general1()
    @_silgen_name("$ss15ContiguousArrayV36_reserveCapacityAssumingUniqueBuffer8oldCountySi_tF") mutating func general4(_ count: Int)
    @_silgen_name("$ss15ContiguousArrayV37_appendElementAssumeUniqueAndCapacity_03newD0ySi_xntF")
    mutating func general3(_ count: Int, _ new: __owned Element)
}
extension Array where Element == AnyObject {
    @_silgen_name("$sSa034_makeUniqueAndReserveCapacityIfNotB0yyFyXl_Ts5") public mutating func objects1() { general1() }
    @_silgen_name("$sSa16_createNewBuffer14bufferIsUnique15minimumCapacity13growForAppendySb_SiSbtFyXl_Ts5")
    public mutating func objects2(_ unique: Bool, _ capacity: Int, _ grow: Bool) { general2(unique, capacity, grow) }
    @_silgen_name("$sSa37_appendElementAssumeUniqueAndCapacity_03newB0ySi_xntFyXl_Ts5")
    public mutating func objects3(_ count: Int, _ new: __owned AnyObject) { general3(count, new) }
    @_silgen_name("$sSa12_endMutationyyFyXl_Ts5") public mutating func objects4() {}
}
extension ContiguousArray where Element == AnyObject {
    @_silgen_name("$ss15ContiguousArrayV034_makeUniqueAndReserveCapacityIfNotD0yyFyXl_Ts5") public mutating func objects1() { general1() }
    @_silgen_name("$ss15ContiguousArrayV36_reserveCapacityAssumingUniqueBuffer8oldCountySi_tFyXl_Ts5")
    public mutating func objects2(_ count: Int) { general4(count) }
    @_silgen_name("$ss15ContiguousArrayV37_appendElementAssumeUniqueAndCapacity_03newD0ySi_xntFyXl_Ts5")
    public mutating func objects3(_ count: Int, _ new: __owned AnyObject) { general3(count, new) }
    @_silgen_name("$ss15ContiguousArrayV12_endMutationyyFyXl_Ts5") public mutating func objects4() {}
    @_silgen_name("$ss15ContiguousArrayV15reserveCapacityyySiFyXl_Ts5") public mutating func objects5(_ n: Int) { reserveCapacity(n) }
}
@_silgen_name("$ss12_ArrayBufferV19_getElementSlowPathyyXlSiFyXl_Ts5")
public func objectAt(_ i: Int, _ buffer: [AnyObject]) -> AnyObject { (buffer as NSArray).object(at: i) as AnyObject }

@_silgen_name("$ss12_ArrayBufferV20_consumeAndCreateNew14bufferIsUnique15minimumCapacity13growForAppendAByxGSb_SiSbtFyXl_Ts5")
public func newBuffer1(_ unique: Bool, _ capacity: Int, _ grow: Bool, _ old: __owned [AnyObject]) -> [AnyObject] {
    var new: [AnyObject] = []
    new.reserveCapacity(max(capacity, grow ? 2 * old.count : 0))
    new.append(contentsOf: old)
    return new
}
@_silgen_name("$ss22_ContiguousArrayBufferV20_consumeAndCreateNew14bufferIsUnique15minimumCapacity13growForAppendAByxGSb_SiSbtFyXl_Ts5")
public func newBuffer2(_ unique: Bool, _ capacity: Int, _ grow: Bool, _ old: __owned ContiguousArray<AnyObject>) -> ContiguousArray<AnyObject> {
    var new: ContiguousArray<AnyObject> = []
    new.reserveCapacity(max(capacity, grow ? 2 * old.count : 0))
    new.append(contentsOf: old)
    return new
}

// MARK: Dispatch, QuartzCore, AppKit, Security

extension DispatchWorkItem {
    @_silgen_name("$s8Dispatch0A8WorkItemC5flags5blockAcA0abC5FlagsV_yyXBtcfc")
    public func start(_ flags: DispatchWorkItemFlags, _ block: @escaping @convention(block) () -> Void) -> DispatchWorkItem {
        DispatchWorkItem(flags: flags, block: block)
    }
}
#if !targetEnvironment(macCatalyst)
extension NSMenuItem {
    public static func sectionHeader(title: String) -> NSMenuItem {
        let item = NSMenuItem(title: title, action: nil, keyEquivalent: "")
        item.isEnabled = false
        return item
    }
}
#endif
@_cdecl("SecTrustCopyCertificateChain")
public func certificates(_ trust: SecTrust) -> Unmanaged<CFArray>? {
    Unmanaged.passRetained((0..<SecTrustGetCertificateCount(trust)).compactMap { SecTrustGetCertificateAtIndex(trust, $0) } as CFArray)
}

// MARK: Foundation

extension Date {
    public static var now: Date { Date() }
}
extension URL {
    public enum DirectoryHintOn11: Hashable { case isDirectory, notDirectory, checkFileSystem, inferFromPath }
    public init(filePath path: String, directoryHint: DirectoryHintOn11 = .inferFromPath, relativeTo base: URL? = nil) {
        switch directoryHint {
        case .isDirectory: self = URL(fileURLWithPath: path, isDirectory: true, relativeTo: base)
        case .notDirectory: self = URL(fileURLWithPath: path, isDirectory: false, relativeTo: base)
        case .checkFileSystem: self = URL(fileURLWithPath: path, relativeTo: base)
        case .inferFromPath: self = URL(fileURLWithPath: path, isDirectory: path.hasSuffix("/"), relativeTo: base)
        }
    }
    public func path(percentEncoded: Bool = true) -> String {
        let text = URLComponents(url: self, resolvingAgainstBaseURL: true)?.percentEncodedPath ?? path
        return percentEncoded ? text : text.removingPercentEncoding ?? text
    }
    public func appending<S: StringProtocol>(path: S, directoryHint: DirectoryHintOn11 = .inferFromPath) -> URL {
        appendingPathComponent(String(path), isDirectory: directoryHint == .isDirectory || path.hasSuffix("/"))
    }
    public func appending<S: StringProtocol>(component: S, directoryHint: DirectoryHintOn11 = .inferFromPath) -> URL {
        appendingPathComponent(String(component), isDirectory: directoryHint == .isDirectory)
    }
    public static var temporaryDirectory: URL { FileManager.default.temporaryDirectory }
    public static var homeDirectory: URL { URL(fileURLWithPath: NSHomeDirectory(), isDirectory: true) }
    public static var applicationSupportDirectory: URL { FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0] }
    public static var cachesDirectory: URL { FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0] }
    public static var documentsDirectory: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0] }
}

final class Running: @unchecked Sendable {
    private let lock = NSLock()
    private var task: URLSessionTask?, stopped = false
    func start(_ t: URLSessionTask) {
        lock.lock()
        task = t
        let stop = stopped
        lock.unlock()
        stop ? t.cancel() : t.resume()
    }
    func stop() {
        lock.lock()
        stopped = true
        let t = task
        lock.unlock()
        t?.cancel()
    }
}
extension URLSession {
    // macOS 11 has no delegate for one task. The delegate of the session still works.
    func result<T>(_ make: @escaping (@escaping (T?, URLResponse?, Error?) -> Void) -> URLSessionTask) async throws -> (T, URLResponse) {
        let running = Running()
        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { c in
                running.start(make { value, response, error in
                    if let value = value, let response = response { c.resume(returning: (value, response)) }
                    else { c.resume(throwing: error ?? URLError(.badServerResponse)) }
                })
            }
        } onCancel: { running.stop() }
    }
    public func data(for request: URLRequest, delegate: URLSessionTaskDelegate? = nil) async throws -> (Data, URLResponse) {
        try await result { self.dataTask(with: request, completionHandler: $0) }
    }
    public func data(from url: URL, delegate: URLSessionTaskDelegate? = nil) async throws -> (Data, URLResponse) {
        try await data(for: URLRequest(url: url), delegate: delegate)
    }
    public func upload(for request: URLRequest, from data: Data, delegate: URLSessionTaskDelegate? = nil) async throws -> (Data, URLResponse) {
        try await result { self.uploadTask(with: request, from: data, completionHandler: $0) }
    }
    public func download(for request: URLRequest, delegate: URLSessionTaskDelegate? = nil) async throws -> (URL, URLResponse) {
        try await result { done in
            self.downloadTask(with: request) { url, response, error in
                // The system deletes the file as soon as this returns
                let kept = url.flatMap { u -> URL? in
                    let new = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
                    return (try? FileManager.default.moveItem(at: u, to: new)).map { new }
                }
                done(kept, response, error)
            }
        }
    }
    public func download(from url: URL, delegate: URLSessionTaskDelegate? = nil) async throws -> (URL, URLResponse) {
        try await download(for: URLRequest(url: url), delegate: delegate)
    }
}

extension URLSession {
    public struct AsyncBytesOn11: AsyncSequence {
        public typealias Element = UInt8
        let data: Data
        public var task: URLSessionDataTask
        @frozen public struct Iterator: AsyncIteratorProtocol {
            public typealias Element = UInt8
            @usableFromInline var buffer: _AsyncBytesBuffer
            public mutating func next() async throws -> UInt8? { try await buffer.next() }
        }
        public __consuming func makeAsyncIterator() -> Iterator { Iterator(buffer: _AsyncBytesBuffer(data)) }
    }
    // All bytes arrive together, at the end
    public func bytes(for request: URLRequest, delegate: URLSessionTaskDelegate? = nil) async throws -> (AsyncBytesOn11, URLResponse) {
        let (data, response) = try await data(for: request, delegate: delegate)
        return (AsyncBytesOn11(data: data, task: dataTask(with: request)), response)
    }
    public func bytes(from url: URL, delegate: URLSessionTaskDelegate? = nil) async throws -> (AsyncBytesOn11, URLResponse) {
        try await bytes(for: URLRequest(url: url), delegate: delegate)
    }
}
@frozen public struct _AsyncBytesBuffer: @unchecked Sendable {
    var storage: AnyObject?
    @usableFromInline var nextPointer: UnsafeMutableRawPointer
    @usableFromInline var endPointer: UnsafeMutableRawPointer
    init(_ data: Data) {
        let d = NSMutableData(data: data)
        storage = d
        nextPointer = d.mutableBytes
        endPointer = nextPointer + d.length
    }
    public mutating func reloadBufferAndNext() async throws -> UInt8? { nil }
    mutating func next() async throws -> UInt8? {
        if nextPointer == endPointer { return nil }
        defer { nextPointer += 1 }
        return nextPointer.load(as: UInt8.self)
    }
}

public protocol SortComparator: Hashable {
    associatedtype Compared
    func compare(_ lhs: Compared, _ rhs: Compared) -> ComparisonResult
    var order: SortOrder { get set }
}
@frozen public enum SortOrder: Hashable, Codable { case forward, reverse }
public struct KeyPathComparator<Compared>: SortComparator {
    public let keyPath: PartialKeyPath<Compared>
    public var order: SortOrder
    let test: (Compared, Compared) -> ComparisonResult
    public init<Value: Comparable>(_ keyPath: KeyPath<Compared, Value>, order: SortOrder = .forward) {
        self.keyPath = keyPath
        self.order = order
        test = { $0[keyPath: keyPath] < $1[keyPath: keyPath] ? .orderedAscending : $0[keyPath: keyPath] == $1[keyPath: keyPath] ? .orderedSame : .orderedDescending }
    }
    public func compare(_ a: Compared, _ b: Compared) -> ComparisonResult { order == .forward ? test(a, b) : test(b, a) }
    public static func == (a: Self, b: Self) -> Bool { a.keyPath == b.keyPath && a.order == b.order }
    public func hash(into h: inout Hasher) { h.combine(keyPath); h.combine(order) }
}
extension Sequence {
    public func sorted<C: SortComparator>(using comparator: C) -> [Element] where C.Compared == Element {
        sorted { comparator.compare($0, $1) == .orderedAscending }
    }
}

public protocol FormatStyleProtocolOn11: Codable, Hashable {
    associatedtype FormatInput
    associatedtype FormatOutput
    func format(_ value: FormatInput) -> FormatOutput
    func locale(_ locale: Locale) -> Self
}
extension FormatStyleProtocolOn11 { public func locale(_ locale: Locale) -> Self { self } }
public enum NumberFormatStyleConfiguration {
    public struct Precision: Codable, Hashable {
        var whole: ClosedRange<Int>?, fraction: ClosedRange<Int>?, significant: ClosedRange<Int>?
        static func limits<R: RangeExpression>(_ r: R) -> ClosedRange<Int> where R.Bound == Int { let x = r.relative(to: 0..<341); return x.lowerBound...max(x.upperBound - 1, x.lowerBound) }
        public static func fractionLength(_ n: Int) -> Precision { Precision(fraction: n...n) }
        public static func fractionLength<R: RangeExpression>(_ r: R) -> Precision where R.Bound == Int { Precision(fraction: limits(r)) }
        public static func significantDigits(_ n: Int) -> Precision { Precision(significant: n...n) }
        public static func significantDigits<R: RangeExpression>(_ r: R) -> Precision where R.Bound == Int { Precision(significant: limits(r)) }
        public static func integerLength(_ n: Int) -> Precision { Precision(whole: n...n) }
    }
    public struct Grouping: Codable, Hashable {
        var on: Bool
        public static var automatic: Grouping { Grouping(on: true) }
        public static var never: Grouping { Grouping(on: false) }
    }
}
struct NumberStyle: Codable, Hashable {
    var locale: Locale
    var precision: NumberFormatStyleConfiguration.Precision? = nil, grouping = true, scale = 1.0
    func text(_ n: NSNumber) -> String {
        let f = NumberFormatter()
        f.numberStyle = .decimal
        f.locale = locale
        f.usesGroupingSeparator = grouping
        f.maximumFractionDigits = 6
        if let r = precision?.fraction { f.minimumFractionDigits = r.lowerBound; f.maximumFractionDigits = r.upperBound }
        if let r = precision?.whole { f.minimumIntegerDigits = r.lowerBound }
        if let r = precision?.significant { f.usesSignificantDigits = true; f.minimumSignificantDigits = max(r.lowerBound, 1); f.maximumSignificantDigits = r.upperBound }
        return f.string(from: scale == 1 ? n : NSNumber(value: n.doubleValue * scale)) ?? "\(n)"
    }
}
public struct FloatingPointFormatStyle<Value: BinaryFloatingPoint>: FormatStyleProtocolOn11 {
    var style: NumberStyle
    public var locale: Locale { get { style.locale } set { style.locale = newValue } }
    public init(locale: Locale = .autoupdatingCurrent) { style = NumberStyle(locale: locale) }
    func with(_ change: (inout NumberStyle) -> Void) -> Self { var s = self; change(&s.style); return s }
    public func precision(_ p: NumberFormatStyleConfiguration.Precision) -> Self { with { $0.precision = p } }
    public func grouping(_ g: NumberFormatStyleConfiguration.Grouping) -> Self { with { $0.grouping = g.on } }
    public func scale(_ m: Double) -> Self { with { $0.scale = m } }
    public func locale(_ l: Locale) -> Self { with { $0.locale = l } }
    public func format(_ value: Value) -> String { style.text(NSNumber(value: Double(value))) }
}
public struct IntegerFormatStyle<Value: BinaryInteger>: FormatStyleProtocolOn11 {
    var style: NumberStyle
    public var locale: Locale { get { style.locale } set { style.locale = newValue } }
    public init(locale: Locale = .autoupdatingCurrent) { style = NumberStyle(locale: locale) }
    func with(_ change: (inout NumberStyle) -> Void) -> Self { var s = self; change(&s.style); return s }
    public func precision(_ p: NumberFormatStyleConfiguration.Precision) -> Self { with { $0.precision = p } }
    public func grouping(_ g: NumberFormatStyleConfiguration.Grouping) -> Self { with { $0.grouping = g.on } }
    public func scale(_ m: Double) -> Self { with { $0.scale = m } }
    public func locale(_ l: Locale) -> Self { with { $0.locale = l } }
    public func format(_ value: Value) -> String { style.text(NSNumber(value: Int64(clamping: value))) }
}
extension FormatStyleProtocolOn11 where Self == FloatingPointFormatStyle<Double> { public static var number: Self { .init() } }
extension FormatStyleProtocolOn11 where Self == IntegerFormatStyle<Int> { public static var number: Self { .init() } }
extension BinaryFloatingPoint {
    public func formatted<S: FormatStyleProtocolOn11>(_ style: S) -> S.FormatOutput where S.FormatInput == Self { style.format(self) }
}
extension BinaryInteger {
    public func formatted<S: FormatStyleProtocolOn11>(_ style: S) -> S.FormatOutput where S.FormatInput == Self { style.format(self) }
}
public struct MeasurementFormatUnitUsage<UnitType: Dimension>: Codable, Hashable {
    var name: String
    public static var general: Self { Self(name: "general") }
    public static var asProvided: Self { Self(name: "asProvided") }
}
extension Measurement where UnitType: Dimension {
    public struct FormatStyleOn11: FormatStyleProtocolOn11 {
        public struct UnitWidth: Codable, Hashable {
            var number: Int
            public static var wide: Self { Self(number: 3) }
            public static var abbreviated: Self { Self(number: 2) }
            public static var narrow: Self { Self(number: 1) }
        }
        public var width: UnitWidth
        public var locale: Locale = .autoupdatingCurrent
        public var usage: MeasurementFormatUnitUsage<UnitType>?
        public var numberFormatStyle: FloatingPointFormatStyle<Double>?
        public func format(_ value: Measurement<UnitType>) -> String {
            let f = MeasurementFormatter()
            f.locale = locale
            f.unitStyle = Formatter.UnitStyle(rawValue: width.number) ?? .medium
            f.unitOptions = usage?.name == "asProvided" ? .providedUnit : .naturalScale
            if let p = numberFormatStyle?.style.precision?.fraction { f.numberFormatter.minimumFractionDigits = p.lowerBound; f.numberFormatter.maximumFractionDigits = p.upperBound }
            return f.string(from: value)
        }
        public func locale(_ l: Locale) -> Self { var s = self; s.locale = l; return s }
    }
    public func formatted<S: FormatStyleProtocolOn11>(_ style: S) -> S.FormatOutput where S.FormatInput == Measurement { style.format(self) }
}
extension FormatStyleProtocolOn11 {
    public static func measurement<U: Dimension>(width: Measurement<U>.FormatStyleOn11.UnitWidth, usage: MeasurementFormatUnitUsage<U> = .general,
        numberFormatStyle: FloatingPointFormatStyle<Double>? = nil) -> Self where Self == Measurement<U>.FormatStyleOn11 {
        Self(width: width, usage: usage, numberFormatStyle: numberFormatStyle)
    }
}

public protocol _FormatSpecifiable: Equatable {
    associatedtype _Arg: CVarArg
    var _arg: _Arg { get }
    var _specifier: String { get }
}
extension Int: _FormatSpecifiable { public var _arg: Int64 { Int64(self) }; public var _specifier: String { "%lld" } }
extension Int32: _FormatSpecifiable { public var _arg: Int32 { self }; public var _specifier: String { "%d" } }
extension Int64: _FormatSpecifiable { public var _arg: Int64 { self }; public var _specifier: String { "%lld" } }
extension UInt: _FormatSpecifiable { public var _arg: UInt64 { UInt64(self) }; public var _specifier: String { "%llu" } }
extension Double: _FormatSpecifiable { public var _arg: Double { self }; public var _specifier: String { "%lf" } }
extension Float: _FormatSpecifiable { public var _arg: Float { self }; public var _specifier: String { "%f" } }
extension CGFloat: _FormatSpecifiable { public var _arg: CGFloat { self }; public var _specifier: String { "%lf" } }

extension String {
    public struct LocalizationValueOn11: Equatable, ExpressibleByStringInterpolation {
        var key: String, arguments: [CVarArg]
        public init(_ value: String) { key = value; arguments = [] }
        public init(stringLiteral value: String) { self.init(value) }
        public init(stringInterpolation i: StringInterpolation) { key = i.key; arguments = i.arguments }
        public static func == (a: LocalizationValueOn11, b: LocalizationValueOn11) -> Bool { a.key == b.key && "\(a.arguments)" == "\(b.arguments)" }
        public struct StringInterpolation: StringInterpolationProtocol {
            var key = "", arguments: [CVarArg] = []
            public init(literalCapacity: Int, interpolationCount: Int) {}
            public mutating func appendLiteral(_ literal: String) { key += literal.replacingOccurrences(of: "%", with: "%%") }
            public mutating func appendInterpolation(_ string: String) { key += "%@"; arguments.append(string) }
            public mutating func appendInterpolation<T: _FormatSpecifiable>(_ value: T) { key += value._specifier; arguments.append(value._arg) }
            public mutating func appendInterpolation<T: _FormatSpecifiable>(_ value: T, specifier: String) { key += specifier; arguments.append(value._arg) }
        }
    }
    static func look(_ v: LocalizationValueOn11, _ table: String?, _ bundle: Bundle?, _ fallback: LocalizationValueOn11? = nil) -> String {
        let text = (bundle ?? .main).localizedString(forKey: v.key, value: fallback?.key, table: table)
        return v.arguments.isEmpty ? text.replacingOccurrences(of: "%%", with: "%") : String(format: text, locale: .current, arguments: v.arguments)
    }
    public init(localized value: LocalizationValueOn11, table: String? = nil, bundle: Bundle? = nil, locale: Locale = .current, comment: StaticString? = nil) {
        self = .look(value, table, bundle)
    }
    public init(localized key: StaticString, defaultValue: LocalizationValueOn11, table: String? = nil, bundle: Bundle? = nil,
                locale: Locale = .current, comment: StaticString? = nil) {
        self = .look(LocalizationValueOn11("\(key)" as String), table, bundle, defaultValue)
    }
}
extension BinaryInteger {
    public func formatted() -> String { NumberFormatter.localizedString(from: NSNumber(value: Int64(clamping: self)), number: .decimal) }
}
extension BinaryFloatingPoint {
    public func formatted() -> String { NumberFormatter.localizedString(from: NSNumber(value: Double(self)), number: .decimal) }
}

public struct LocalizedStringResource: Equatable, ExpressibleByStringInterpolation {
    public let key: String
    public let defaultValue: String.LocalizationValueOn11
    public init(stringLiteral value: String) { key = value; defaultValue = .init(value) }
    public init(stringInterpolation i: String.LocalizationValueOn11.StringInterpolation) { defaultValue = .init(stringInterpolation: i); key = defaultValue.key }
}
extension String {
    public init(localized resource: LocalizedStringResource) { self = .look(resource.defaultValue, nil, nil) }
}
@dynamicMemberLookup public struct AttributedString: Hashable {
    var text: String
    public init(_ text: String) { self.text = text }
    public init(localized resource: LocalizedStringResource) { text = String(localized: resource) }
    public struct CharacterView: BidirectionalCollection {
        let text: String
        public var startIndex: String.Index { text.startIndex }
        public var endIndex: String.Index { text.endIndex }
        public func index(after i: String.Index) -> String.Index { text.index(after: i) }
        public func index(before i: String.Index) -> String.Index { text.index(before: i) }
        public subscript(i: String.Index) -> Character { text[i] }
    }
    public var characters: CharacterView { CharacterView(text: text) }
    public subscript(dynamicMember name: String) -> Int { 0 }
}

// MARK: SwiftUI: styles

public enum Paint { case color(Color), view(AnyView), other }

/// A style that SwiftUI on macOS 11 cannot draw itself
public protocol Drawn {
    var paint: Paint { get }
}
func paint<S: ShapeStyle>(_ s: S) -> Paint {
    if let c = s as? Color { return .color(c) }
    if let d = s as? Drawn { return d.paint }
    return .view(AnyView(Rectangle().fill(s)))
}
extension View {
    func inked(_ p: Paint) -> AnyView {
        switch p {
        case .color(let c): return AnyView(foregroundColor(c))
        case .view(let v): return AnyView(foregroundColor(.clear).overlay(v.mask(self)))
        case .other: return AnyView(self)
        }
    }
    func behind(_ p: Paint) -> AnyView {
        switch p {
        case .color(let c): return AnyView(background(c))
        case .view(let v): return AnyView(background(v))
        case .other: return AnyView(self)
        }
    }
}
extension Paint {
    var asView: AnyView {
        switch self {
        case .color(let c): return AnyView(c)
        case .view(let v): return v
        case .other: return AnyView(Color.primary)
        }
    }
}
extension _ShapeView where Style: Drawn {
    var drawn: AnyView {
        if case .color(let c) = style.paint { return AnyView(shape.fill(c, style: fillStyle)) }
        return AnyView(style.paint.asView.clipShape(shape, style: fillStyle))
    }
}
extension ShapeStyle where Self: Drawn {
    public static func _makeView<S: Shape>(view: _GraphValue<_ShapeView<S, Self>>, inputs: _ViewInputs) -> _ViewOutputs {
        AnyView._makeView(view: view[\.drawn], inputs: inputs)
    }
}

@frozen public struct HierarchicalShapeStyle: ShapeStyle, Drawn {
    var id: UInt32
    public static let primary = HierarchicalShapeStyle(id: 0)
    public static let secondary = HierarchicalShapeStyle(id: 1)
    public static let tertiary = HierarchicalShapeStyle(id: 2)
    public static let quaternary = HierarchicalShapeStyle(id: 3)
    public var paint: Paint {
        .color([Color.primary, .secondary, Color(PlatformColor.tertiaryLabelColor), Color(PlatformColor.quaternaryLabelColor)][min(Int(id), 3)])
    }
}
@frozen public struct AnyShapeStyle: ShapeStyle, Drawn {
    @usableFromInline final class Box { let paint: Paint; init(_ p: Paint) { paint = p } }
    var storage: Box
    public init<S: ShapeStyle>(_ style: S) { storage = Box(MacOS11.paint(style)) }
    public var paint: Paint { storage.paint }
}
@frozen public struct _OpacityShapeStyle<Style: ShapeStyle>: ShapeStyle, Drawn {
    public var style: Style
    public var opacity: Float
    public var paint: Paint {
        switch MacOS11.paint(style) {
        case .color(let c): return .color(c.opacity(Double(opacity)))
        case .view(let v): return .view(AnyView(v.opacity(Double(opacity))))
        case .other: return .other
        }
    }
}
public struct TintShapeStyle: ShapeStyle, Drawn {
    public init() {}
    public var paint: Paint { .color(.accentColor) }
}
#if targetEnvironment(macCatalyst)
struct Blur: UIViewRepresentable {
    let material: UIBlurEffect.Style
    func makeUIView(context: Context) -> UIVisualEffectView { UIVisualEffectView(effect: UIBlurEffect(style: material)) }
    func updateUIView(_ v: UIVisualEffectView, context: Context) { v.effect = UIBlurEffect(style: material) }
}
let materials: [UIBlurEffect.Style] = [.systemUltraThinMaterial, .systemThinMaterial, .systemMaterial, .systemThickMaterial,
                                       .systemChromeMaterial, .systemChromeMaterial]
#else
struct Blur: NSViewRepresentable {
    let material: NSVisualEffectView.Material
    func makeNSView(context: Context) -> NSVisualEffectView {
        let v = NSVisualEffectView()
        v.material = material
        v.blendingMode = .withinWindow
        return v
    }
    func updateNSView(_ v: NSVisualEffectView, context: Context) { v.material = material }
}
let materials: [NSVisualEffectView.Material] = [.hudWindow, .popover, .menu, .sidebar, .windowBackground, .titlebar]
#endif
public struct Material: ShapeStyle, Drawn {
    var number: Int
    public static let ultraThin = Material(number: 0), thin = Material(number: 1), regular = Material(number: 2),
                      thick = Material(number: 3), ultraThick = Material(number: 4), bar = Material(number: 5)
    public var paint: Paint {
        .view(AnyView(Blur(material: materials[number])))
    }
}
@frozen public struct _ForegroundStyleModifier<Style: ShapeStyle>: ViewModifier {
    public var style: Style
    public func body(content: Content) -> some View { content.inked(paint(style)) }
}
@frozen public struct _ForegroundStyleModifier2<S1: ShapeStyle, S2: ShapeStyle>: ViewModifier {
    public var primary: S1
    public var secondary: S2
    public func body(content: Content) -> some View { content.inked(paint(primary)) }
}
@frozen public struct _BackgroundStyleModifier<Style: ShapeStyle>: ViewModifier {
    public var style: Style
    public var ignoresSafeAreaEdges: Edge.Set
    public func body(content: Content) -> some View { content.background(paint(style).asView.edgesIgnoringSafeArea(ignoresSafeAreaEdges)) }
}
@frozen public struct _OverlayStyleModifier<Style: ShapeStyle>: ViewModifier {
    public var style: Style
    public var ignoresSafeAreaEdges: Edge.Set
    public func body(content: Content) -> some View { content.overlay(paint(style).asView.edgesIgnoringSafeArea(ignoresSafeAreaEdges)) }
}
@frozen public struct _BackgroundShapeModifier<Style: ShapeStyle, Bounds: Shape>: ViewModifier {
    public var style: Style
    public var shape: Bounds
    public var fillStyle: FillStyle
    public func body(content: Content) -> some View { content.background(paint(style).asView.clipShape(shape, style: fillStyle)) }
}
@frozen public struct _InsettableBackgroundShapeModifier<Style: ShapeStyle, Bounds: InsettableShape>: ViewModifier {
    public var style: Style
    public var shape: Bounds
    public var fillStyle: FillStyle
    public func body(content: Content) -> some View { content.background(paint(style).asView.clipShape(shape, style: fillStyle)) }
}
@frozen public struct StrokeShapeView<Content: Shape, Style: ShapeStyle, Background: View>: View {
    var view: ModifiedContent<_ShapeView<_StrokedShape<Content>, Style>, _BackgroundModifier<Background>>
    public var body: some View { view }
}
extension Color {
#if targetEnvironment(macCatalyst)
    public init(uiColor: UIColor) { self.init(uiColor) }
#else
    public init(nsColor: NSColor) { self.init(nsColor) }
#endif
    public static var cyan: Color { Color(PlatformColor.systemTeal) }
    public static var teal: Color { Color(PlatformColor.systemTeal) }
    public static var indigo: Color { Color(PlatformColor.systemIndigo) }
    public static var mint: Color { Color(.sRGB, red: 0, green: 0.78, blue: 0.75, opacity: 1) }
    public static var brown: Color { Color(PlatformColor.systemBrown) }
}
@_silgen_name("$s7SwiftUI4FontV6system4size6weight6designAC12CoreGraphics7CGFloatV_AC6WeightVAC6DesignOtFZ")
func olderSystemFont(_ size: CGFloat, _ weight: Font.Weight, _ design: Font.Design) -> Font
extension Font {
    public static func system(size: CGFloat, weight: Weight? = nil, design: Design? = nil) -> Font {
        olderSystemFont(size, weight ?? .regular, design ?? .default)
    }
    public static func system(_ style: TextStyle, design: Design? = nil, weight: Weight? = nil) -> Font {
        let make: (TextStyle, Design) -> Font = Font.system(_:design:)
        let f = make(style, design ?? .default)
        return weight.map { f.weight($0) } ?? f
    }
    public func monospaced() -> Font { self }
}
extension Text {
    public func foregroundStyle<S: ShapeStyle>(_ style: S) -> Text {
        if case .color(let c) = paint(style) { return foregroundColor(c) }
        return self
    }
    public func monospacedDigit() -> Text { self }
    public func monospaced(_ isActive: Bool = true) -> Text { self }
}

@frozen public struct RectangleCornerRadii: Equatable {
    var topLeft: CGFloat, topRight: CGFloat, bottomRight: CGFloat, bottomLeft: CGFloat
    public init(topLeft: CGFloat, topRight: CGFloat, bottomRight: CGFloat, bottomLeft: CGFloat) {
        self.topLeft = topLeft; self.topRight = topRight; self.bottomRight = bottomRight; self.bottomLeft = bottomLeft
    }
}
@frozen public struct UnevenRoundedRectangle: Shape {
    public var cornerRadii: RectangleCornerRadii
    public var style: RoundedCornerStyle
    public func path(in r: CGRect) -> Path {
        let most = min(r.width, r.height) / 2, c = cornerRadii
        return Path { p in
            p.move(to: CGPoint(x: r.midX, y: r.minY))
            p.addArc(tangent1End: CGPoint(x: r.maxX, y: r.minY), tangent2End: CGPoint(x: r.maxX, y: r.maxY), radius: min(c.topRight, most))
            p.addArc(tangent1End: CGPoint(x: r.maxX, y: r.maxY), tangent2End: CGPoint(x: r.minX, y: r.maxY), radius: min(c.bottomRight, most))
            p.addArc(tangent1End: CGPoint(x: r.minX, y: r.maxY), tangent2End: CGPoint(x: r.minX, y: r.minY), radius: min(c.bottomLeft, most))
            p.addArc(tangent1End: CGPoint(x: r.minX, y: r.minY), tangent2End: CGPoint(x: r.maxX, y: r.minY), radius: min(c.topLeft, most))
            p.closeSubpath()
        }
    }
}

// MARK: SwiftUI: controls

public struct ButtonRole: Equatable {
    var id: Int
    public static let destructive = ButtonRole(id: 1), cancel = ButtonRole(id: 4)
}
extension Button {
    public init(role: ButtonRole?, action: @escaping () -> Void, @ViewBuilder label: () -> Label) {
        self.init(action: action, label: label)
    }
}
extension Button where Label == Text {
    public init(_ titleKey: LocalizedStringKey, role: ButtonRole?, action: @escaping () -> Void) {
        self.init(role: role, action: action) { Text(titleKey) }
    }
    public init<S: StringProtocol>(_ title: S, role: ButtonRole?, action: @escaping () -> Void) {
        self.init(role: role, action: action) { Text(title) }
    }
}
extension TextField where Label == Text {
    public init(_ titleKey: LocalizedStringKey, text: Binding<String>, axis: Axis) { self.init(titleKey, text: text) }
    public init(_ titleKey: LocalizedStringKey, text: Binding<String>, prompt: Text?) { self.init(titleKey, text: text) }
}
public struct LabeledContent<Label, Content> { let label: Label, content: Content }
extension LabeledContent: View where Label: View, Content: View {
    public init(@ViewBuilder content: () -> Content, @ViewBuilder label: () -> Label) { self.label = label(); self.content = content() }
    public var body: some View { HStack { label; Spacer(); content.foregroundColor(.secondary) } }
}
extension LabeledContent where Label == Text, Content == Text {
    public init<S: StringProtocol>(_ titleKey: LocalizedStringKey, value: S) { label = Text(titleKey); content = Text(value) }
    public init<S1: StringProtocol, S2: StringProtocol>(_ title: S1, value: S2) { label = Text(title); content = Text(value) }
}
extension LabeledContent where Label == Text, Content: View {
    public init(_ titleKey: LocalizedStringKey, @ViewBuilder content: () -> Content) { label = Text(titleKey); self.content = content() }
}
public struct ContentUnavailableView<Label: View, Description: View, Actions: View>: View {
    let label: Label, about: Description, actions: Actions
    public init(@ViewBuilder label: () -> Label, @ViewBuilder description: () -> Description, @ViewBuilder actions: () -> Actions) {
        self.label = label(); about = description(); self.actions = actions()
    }
    public var body: some View {
        VStack(spacing: 10) { label.font(.title2); about.foregroundColor(.secondary); actions }
            .padding().frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
extension ContentUnavailableView where Label == SwiftUI.Label<Text, Image>, Description == Text?, Actions == EmptyView {
    public init(_ title: LocalizedStringKey, systemImage name: String, description: Text? = nil) {
        self.init(label: { SwiftUI.Label(title, systemImage: name) }, description: { description }, actions: { EmptyView() })
    }
}
public struct OpenSettingsAction {
    public func callAsFunction() {
#if !targetEnvironment(macCatalyst)
        NSApp.activate(ignoringOtherApps: true)
        NSApp.sendAction(Selector(("showPreferencesWindow:")), to: nil, from: nil)
#endif
    }
}
extension EnvironmentValues { public var openSettings: OpenSettingsAction { OpenSettingsAction() } }
extension WindowGroup {
    public init(id: String?, title: Text?, lazyContent: @escaping () -> Content) {
        if let id = id { self.init(id: id, content: lazyContent) } else { self.init(content: lazyContent) }
    }
}
@frozen public struct _TagTraitWritingModifier<TagValue: Hashable>: ViewModifier {
    public let tag: TagValue
    public let includeOptional: Bool
    public func body(content: Content) -> some View { content.tag(tag) }
}
public struct ContainerBackgroundPlacement: Hashable {
    var id: Int
    public static let widget = Self(id: 0), window = Self(id: 1), navigation = Self(id: 2)
}
public struct BorderedProminentButtonStyle: PrimitiveButtonStyle {
    public init() {}
    public func makeBody(configuration: Configuration) -> some View {
        Button(action: configuration.trigger) { configuration.label.foregroundColor(.white) }
            .buttonStyle(Filled())
    }
    struct Filled: ButtonStyle {
        func makeBody(configuration: Configuration) -> some View {
            configuration.label.padding(.horizontal, 8).padding(.vertical, 3)
                .background(RoundedRectangle(cornerRadius: 5).fill(Color.accentColor).opacity(configuration.isPressed ? 0.7 : 1))
        }
    }
}
public struct TitleAndIconLabelStyle: LabelStyle {
    public init() {}
    public func makeBody(configuration: Configuration) -> some View { HStack(spacing: 6) { configuration.icon; configuration.title } }
}
@frozen public enum Visibility: Hashable, CaseIterable { case automatic, visible, hidden }
@frozen public enum VerticalEdge: Int8, CaseIterable, Codable {
    case top, bottom
    @frozen public struct Set: OptionSet {
        public let rawValue: Int8
        public init(rawValue: Int8) { self.rawValue = rawValue }
        public init(_ e: VerticalEdge) { rawValue = 1 << e.rawValue }
        public static let top = Set(.top), bottom = Set(.bottom), all = Set([.top, .bottom])
    }
}
public protocol FormStyle {
    associatedtype Body: View
    @ViewBuilder func makeBody(configuration: Configuration) -> Body
    typealias Configuration = FormStyleConfiguration
}
public struct FormStyleConfiguration {
    public struct Content: View { public var body: some View { EmptyView() } }
    public let content: Content
}
public struct GroupedFormStyle: FormStyle {
    public init() {}
    public func makeBody(configuration: Configuration) -> some View { configuration.content }
}
extension FormStyle where Self == GroupedFormStyle {
    public static var grouped: GroupedFormStyle { GroupedFormStyle() }
}
public protocol TextSelectability { static var allowsSelection: Bool { get } }
public struct EnabledTextSelectability: TextSelectability {
    public static let allowsSelection = true
    public init() {}
}
public struct SymbolRenderingMode {
    var id: Int
    public static let monochrome = SymbolRenderingMode(id: 0), multicolor = SymbolRenderingMode(id: 1),
                      hierarchical = SymbolRenderingMode(id: 2), palette = SymbolRenderingMode(id: 3)
}
extension Image {
    public func symbolRenderingMode(_ mode: SymbolRenderingMode?) -> Image { self }
}
public struct ContentTransition: Equatable {
    var id: Int
    public static let identity = ContentTransition(id: 0), opacity = ContentTransition(id: 1), interpolate = ContentTransition(id: 2)
    public static func numericText(countsDown: Bool = false) -> ContentTransition { opacity }
}
public struct SubmitTriggers: OptionSet {
    public let rawValue: Int
    public init(rawValue: Int) { self.rawValue = rawValue }
    public static let text = SubmitTriggers(rawValue: 1), search = SubmitTriggers(rawValue: 2)
}
public struct DismissAction {
    var close: () -> Void
    public func callAsFunction() { close() }
}
public struct OpenURLResultKey: EnvironmentKey { public static let defaultValue: Int = 0 }
enum Keys {
    struct Tint: EnvironmentKey { static var defaultValue: AnyShapeStyle? { nil } }
    struct TintColor: EnvironmentKey { static var defaultValue: Color? { nil } }
    struct Transition: EnvironmentKey { static var defaultValue: ContentTransition { .identity } }
    struct Mode: EnvironmentKey { static var defaultValue: SymbolRenderingMode? { nil } }
    struct Indicator: EnvironmentKey { static var defaultValue: Visibility { .automatic } }
}
extension EnvironmentValues {
    public var dismiss: DismissAction { let p = presentationMode; return DismissAction { p.wrappedValue.dismiss() } }
    public var tint: AnyShapeStyle? { get { self[Keys.Tint.self] } set { self[Keys.Tint.self] = newValue } }
    public var tintColor: Color? { get { self[Keys.TintColor.self] } set { self[Keys.TintColor.self] = newValue } }
    public var contentTransition: ContentTransition { get { self[Keys.Transition.self] } set { self[Keys.Transition.self] = newValue } }
    public var symbolRenderingMode: SymbolRenderingMode? { get { self[Keys.Mode.self] } set { self[Keys.Mode.self] = newValue } }
    public var menuIndicatorVisibility: Visibility { get { self[Keys.Indicator.self] } set { self[Keys.Indicator.self] = newValue } }
}

// MARK: SwiftUI: work and focus

final class Work: ObservableObject {
    var task: Task<Void, Never>?
}
struct Runs<V: View, ID: Equatable>: View {
    let content: V, id: ID, priority: TaskPriority, action: @Sendable () async -> Void
    @StateObject var work = Work()
    func start() {
        work.task?.cancel()
        work.task = Task(priority: priority, operation: action)
    }
    var body: some View {
        content.onAppear(perform: start).onDisappear { work.task?.cancel() }.onChange(of: id) { _ in start() }
    }
}
@frozen public struct _TaskModifier: ViewModifier {
    public var action: @Sendable () async -> Void
    public var priority: TaskPriority
    public init(priority: TaskPriority, action: @escaping @Sendable () async -> Void) { self.priority = priority; self.action = action }
    public func body(content: Content) -> some View { Runs(content: content, id: 0, priority: priority, action: action) }
}
@frozen public struct _TaskValueModifier<Value: Equatable>: ViewModifier {
    public var action: @Sendable () async -> Void
    public var priority: TaskPriority
    public var value: Value
    public init(value: Value, priority: TaskPriority, action: @escaping @Sendable () async -> Void) {
        self.action = action; self.priority = priority; self.value = value
    }
    public func body(content: Content) -> some View { Runs(content: content, id: value, priority: priority, action: action) }
}
struct Watches<V: View, T: Equatable>: View {
    let content: V, value: T, initial: Bool, action: (T, T) -> Void
    var body: some View {
        content.onAppear { if initial { action(value, value) } }.onChange(of: value) { [value] new in action(value, new) }
    }
}
struct Question<V: View, A: View, M: View>: View {
    let content: V, title: Text
    @Binding var shown: Bool
    let actions: A, message: M
    var body: some View {
        content.sheet(isPresented: $shown) {
            VStack(spacing: 12) {
                title.font(.headline)
                message
                HStack { actions }.simultaneousGesture(TapGesture().onEnded { shown = false })
            }.padding(20).frame(minWidth: 260)
        }
    }
}
extension View {
    public func textSelection<S: TextSelectability>(_ selectability: S) -> some View { self }
    public func formStyle<S: FormStyle>(_ style: S) -> some View { self }
    public func onChange<V: Equatable>(of value: V, initial: Bool = false, _ action: @escaping (V, V) -> Void) -> some View {
        Watches(content: self, value: value, initial: initial, action: action)
    }
    public func onChange<V: Equatable>(of value: V, initial: Bool = false, _ action: @escaping () -> Void) -> some View {
        Watches(content: self, value: value, initial: initial) { _, _ in action() }
    }
    public func onSubmit(of triggers: SubmitTriggers = .text, _ action: @escaping () -> Void) -> some View { self }
    public func fontWeight(_ weight: Font.Weight?) -> some View { self }
    public func monospacedDigit() -> some View { self }
    public func scrollContentBackground(_ visibility: Visibility) -> some View { self }
    public func listRowSeparator(_ visibility: Visibility, edges: VerticalEdge.Set = .all) -> some View { self }
    public func containerBackground<V: View>(for container: ContainerBackgroundPlacement, alignment: Alignment = .center,
                                             @ViewBuilder content: () -> V) -> some View { background(content(), alignment: alignment) }
    public func lineLimit(_ limit: ClosedRange<Int>) -> some View { lineLimit(limit.upperBound) }
    public func menuIndicator(_ visibility: Visibility) -> some View { self }
    public func safeAreaInset<V: View>(edge: VerticalEdge, alignment: HorizontalAlignment = .center, spacing: CGFloat? = nil,
                                       @ViewBuilder content: () -> V) -> some View {
        VStack(alignment: alignment, spacing: spacing ?? 0) {
            if edge == .top { content() }
            self
            if edge == .bottom { content() }
        }
    }
    public func alert<A: View>(_ titleKey: LocalizedStringKey, isPresented: Binding<Bool>, @ViewBuilder actions: () -> A) -> some View {
        Question(content: self, title: Text(titleKey), shown: isPresented, actions: actions(), message: EmptyView())
    }
    public func alert<A: View, M: View>(_ titleKey: LocalizedStringKey, isPresented: Binding<Bool>, @ViewBuilder actions: () -> A,
                                        @ViewBuilder message: () -> M) -> some View {
        Question(content: self, title: Text(titleKey), shown: isPresented, actions: actions(), message: message())
    }
    public func confirmationDialog<S: StringProtocol, A: View, M: View>(
        _ title: S, isPresented: Binding<Bool>, titleVisibility: Visibility = .automatic, @ViewBuilder actions: () -> A,
        @ViewBuilder message: () -> M) -> some View {
        Question(content: self, title: Text(title), shown: isPresented, actions: actions(), message: message())
    }
}
public struct WindowResizability {
    var id: Int
    public static var automatic = WindowResizability(id: 0), contentSize = WindowResizability(id: 1), contentMinSize = WindowResizability(id: 2)
}
extension Scene {
    public func windowResizability(_ resizability: WindowResizability) -> some Scene { self }
    public func defaultSize(width: CGFloat, height: CGFloat) -> some Scene { self }
    public func defaultSize(_ size: CGSize) -> some Scene { self }
}
public protocol CoordinateSpaceProtocol { var coordinateSpace: CoordinateSpace { get } }
public struct NamedCoordinateSpace: CoordinateSpaceProtocol, Equatable {
    public var coordinateSpace: CoordinateSpace
}
public struct LocalCoordinateSpace: CoordinateSpaceProtocol {
    public init() {}
    public var coordinateSpace: CoordinateSpace { .local }
}
public struct GlobalCoordinateSpace: CoordinateSpaceProtocol {
    public init() {}
    public var coordinateSpace: CoordinateSpace { .global }
}
extension CoordinateSpaceProtocol where Self == NamedCoordinateSpace {
    public static func named<H: Hashable>(_ name: H) -> NamedCoordinateSpace { NamedCoordinateSpace(coordinateSpace: .named(AnyHashable(name))) }
}
extension CoordinateSpaceProtocol where Self == LocalCoordinateSpace { public static var local: LocalCoordinateSpace { .init() } }
extension CoordinateSpaceProtocol where Self == GlobalCoordinateSpace { public static var global: GlobalCoordinateSpace { .init() } }
extension GeometryProxy {
    public func frame<C: CoordinateSpaceProtocol>(in space: C) -> CGRect { frame(in: space.coordinateSpace) }
}
extension DragGesture {
    public init<C: CoordinateSpaceProtocol>(minimumDistance: CGFloat = 10, coordinateSpace: C) {
        self.init(minimumDistance: minimumDistance, coordinateSpace: coordinateSpace.coordinateSpace)
    }
}

// MARK: SwiftUI: shapes, focus, time

extension Shape {
    var filled: _ShapeView<Self, ForegroundStyle> { _ShapeView(shape: self, style: ForegroundStyle()) }
    public static func _makeView(view: _GraphValue<Self>, inputs: _ViewInputs) -> _ViewOutputs {
        _ShapeView<Self, ForegroundStyle>._makeView(view: view[\.filled], inputs: inputs)
    }
    public static func _makeViewList(view: _GraphValue<Self>, inputs: _ViewListInputs) -> _ViewListOutputs {
        _ShapeView<Self, ForegroundStyle>._makeViewList(view: view[\.filled], inputs: inputs)
    }
}
@frozen @propertyWrapper public struct FocusState<Value: Hashable>: DynamicProperty {
    @frozen @propertyWrapper public struct Binding {
        var _binding: SwiftUI.Binding<Value>
        public var wrappedValue: Value { get { _binding.wrappedValue } nonmutating set { _binding.wrappedValue = newValue } }
        public var projectedValue: Binding { self }
    }
    @usableFromInline final class Place { var value: Value; init(_ v: Value) { value = v } }
    var value: Value
    var location: Place?
    var resetValue: Value
    init(_ v: Value) { value = v; resetValue = v; location = Place(v) }
    public init() where Value == Bool { self.init(false) }
    public init<T: Hashable>() where Value == T? { self.init(nil) }
    public var wrappedValue: Value { get { location?.value ?? value } nonmutating set { location?.value = newValue } }
    public var projectedValue: Binding { Binding(_binding: .init(get: { wrappedValue }, set: { wrappedValue = $0 })) }
}
extension View {
    public func focused(_ condition: FocusState<Bool>.Binding) -> some View { self }
    public func focused<Value: Hashable>(_ binding: FocusState<Value>.Binding, equals value: Value) -> some View { self }
}
public protocol TimelineSchedule {
    associatedtype Entries: Sequence where Entries.Element == Date
    func entries(from start: Date, mode: Mode) -> Entries
    typealias Mode = TimelineScheduleMode
}
public enum TimelineScheduleMode { case normal, lowFrequency }
public struct Moments: Sequence, IteratorProtocol {
    var at: Date, step: TimeInterval
    public mutating func next() -> Date? { defer { at += step }; return at }
}
public struct AnimationTimelineSchedule: TimelineSchedule {
    let step: Double, paused: Bool
    public init(minimumInterval: Double? = nil, paused: Bool = false) { step = minimumInterval ?? 1.0 / 60; self.paused = paused }
    public func entries(from start: Date, mode: TimelineScheduleMode) -> Moments { Moments(at: start, step: paused ? 1e9 : step) }
}
public struct EveryMinuteTimelineSchedule: TimelineSchedule {
    public init() {}
    public func entries(from start: Date, mode: TimelineScheduleMode) -> Moments { Moments(at: start, step: 60) }
}
public struct PeriodicTimelineSchedule: TimelineSchedule {
    let step: TimeInterval
    public init(from start: Date, by interval: TimeInterval) { step = interval }
    public func entries(from start: Date, mode: TimelineScheduleMode) -> Moments { Moments(at: start, step: step) }
}
final class Clock: ObservableObject {
    @Published var now = Date()
    var timer: Timer?
}
public struct TimelineView<Schedule: TimelineSchedule, Content> {
    public struct Context { public let date: Date }
    let schedule: Schedule, make: (Context) -> Content
    @StateObject var clock = Clock()
}
extension TimelineView: View where Content: View {
    public init(_ schedule: Schedule, @ViewBuilder content: @escaping (Context) -> Content) { self.schedule = schedule; make = content }
    public var body: some View {
        make(Context(date: clock.now)).onAppear {
            var i = schedule.entries(from: Date(), mode: .normal).makeIterator()
            guard let a = i.next(), let b = i.next(), b.timeIntervalSince(a) < 1e8 else { return }
            clock.timer = .scheduledTimer(withTimeInterval: b.timeIntervalSince(a), repeats: true) { [weak clock] _ in clock?.now = Date() }
        }.onDisappear { clock.timer?.invalidate() }
    }
}

// MARK: SwiftUI: tables

public protocol TableColumnContent {
    associatedtype TableRowValue: Identifiable
    associatedtype TableColumnSortComparator: SortComparator
    associatedtype TableColumnBody
}
public protocol TableRowContent { associatedtype TableRowValue: Identifiable }
extension Never: SortComparator {
    public typealias Compared = Never
    public func compare(_ a: Never, _ b: Never) -> ComparisonResult { .orderedSame }
    public var order: SortOrder { get { .forward } set {} }
}
struct Column { var title: AnyView, width: (CGFloat?, CGFloat?, CGFloat?), cell: (Any) -> AnyView }
protocol HasColumns { var columns: [Column] { get } }
public struct TableColumn<RowValue: Identifiable, Sort: SortComparator, Content: View, Label: View>: TableColumnContent, HasColumns {
    public typealias TableRowValue = RowValue
    public typealias TableColumnSortComparator = Sort
    public typealias TableColumnBody = Never
    var label: Label, content: (RowValue) -> Content, size: (CGFloat?, CGFloat?, CGFloat?) = (nil, nil, nil)
    var columns: [Column] { [Column(title: AnyView(label), width: size) { [content] in AnyView(content($0 as! RowValue)) }] }
    public func width(_ width: CGFloat? = nil) -> TableColumn { var c = self; c.size = (width, width, width); return c }
    public func width(min: CGFloat? = nil, ideal: CGFloat? = nil, max: CGFloat? = nil) -> TableColumn { var c = self; c.size = (min, ideal, max); return c }
}
extension TableColumn where Sort == Never, Label == Text {
    public init(_ titleKey: LocalizedStringKey, @ViewBuilder content: @escaping (RowValue) -> Content) { label = Text(titleKey); self.content = content }
    public init<S: StringProtocol>(_ title: S, @ViewBuilder content: @escaping (RowValue) -> Content) { label = Text(title); self.content = content }
}
extension TableColumn where Sort == KeyPathComparator<RowValue>, Label == Text {
    public init<V: Comparable>(_ titleKey: LocalizedStringKey, value: KeyPath<RowValue, V>, @ViewBuilder content: @escaping (RowValue) -> Content) {
        label = Text(titleKey); self.content = content
    }
}
@frozen public struct TupleTableColumnContent<RowValue: Identifiable, Sort: SortComparator, T>: TableColumnContent, HasColumns {
    public typealias TableRowValue = RowValue
    public typealias TableColumnSortComparator = Sort
    public typealias TableColumnBody = Never
    public var value: T
    var columns: [Column] { Mirror(reflecting: value).children.flatMap { ($0.value as? HasColumns)?.columns ?? [] } }
}
public struct TableForEachContent<Data: RandomAccessCollection>: TableRowContent where Data.Element: Identifiable {
    public typealias TableRowValue = Data.Element
    let data: Data
}
public struct Table<Value, Rows: TableRowContent, Columns: TableColumnContent>: View where Value == Rows.TableRowValue, Rows.TableRowValue == Columns.TableRowValue {
    let rows: () -> [Value], columns: [Column]
    var chosen: (Value.ID) -> Bool = { _ in false }, choose: (Value.ID) -> Void = { _ in }
    func cell(_ c: Column, _ v: AnyView) -> some View {
        v.lineLimit(1).frame(minWidth: c.width.0 ?? 40, idealWidth: c.width.1, maxWidth: c.width.2 ?? .infinity, alignment: .leading)
    }
    func line(_ make: @escaping (Column) -> AnyView) -> some View {
        HStack(spacing: 8) { ForEach(columns.indices, id: \.self) { i in cell(columns[i], make(columns[i])) } }.padding(.horizontal, 8)
    }
    public var body: some View {
        VStack(spacing: 0) {
            line { $0.title }.font(.subheadline).padding(.vertical, 4)
            Divider()
            ScrollView {
                LazyVStack(spacing: 0) {
                    ForEach(rows()) { row in
                        line { $0.cell(row) }.padding(.vertical, 4).contentShape(Rectangle())
                            .background(chosen(row.id) ? Color.accentColor.opacity(0.3) : Color.clear).onTapGesture { choose(row.id) }
                    }
                }
            }
        }
    }
}
extension Table {
    init<D: RandomAccessCollection>(_ data: D, _ columns: Columns) where Rows == TableForEachContent<D>, Columns.TableRowValue == D.Element {
        rows = { Array(data) }
        self.columns = (columns as? HasColumns)?.columns ?? []
    }
    public init<D: RandomAccessCollection>(_ data: D, columns: () -> Columns) where Rows == TableForEachContent<D>, Columns.TableRowValue == D.Element {
        self.init(data, columns())
    }
    public init<D: RandomAccessCollection>(_ data: D, selection: Binding<D.Element.ID?>, columns: () -> Columns)
        where Rows == TableForEachContent<D>, Columns.TableRowValue == D.Element {
        self.init(data, columns())
        chosen = { selection.wrappedValue == $0 }
        choose = { selection.wrappedValue = $0 }
    }
    public init<D: RandomAccessCollection>(_ data: D, selection: Binding<Set<D.Element.ID>>, columns: () -> Columns)
        where Rows == TableForEachContent<D>, Columns.TableRowValue == D.Element {
        self.init(data, columns())
        chosen = { selection.wrappedValue.contains($0) }
        choose = { selection.wrappedValue = commandKey() ? selection.wrappedValue.symmetricDifference([$0]) : [$0] }
    }
}

// MARK: SwiftUI: the rest

public struct DisabledTextSelectability: TextSelectability {
    public static let allowsSelection = false
    public init() {}
}
public struct SearchFieldPlacement {
    var id: Int
    public static let automatic = Self(id: 0), toolbar = Self(id: 1), sidebar = Self(id: 2)
}
@frozen public enum HorizontalEdge: Int8, CaseIterable, Codable { case leading, trailing }
struct Presents<Item>: View {
    let content: AnyView, title: Text
    @Binding var shown: Bool
    let item: Item?, parts: (Item) -> (AnyView, AnyView)
    var body: some View {
        content.sheet(isPresented: $shown) {
            if let i = item {
                VStack(spacing: 12) {
                    title.font(.headline)
                    parts(i).1
                    HStack { parts(i).0 }.simultaneousGesture(TapGesture().onEnded { shown = false })
                }.padding(20).frame(minWidth: 260)
            }
        }
    }
}
extension View {
    public func searchable(text: Binding<String>, placement: SearchFieldPlacement = .automatic, prompt: Text? = nil) -> some View {
        VStack(spacing: 0) {
            TextField("", text: text).textFieldStyle(RoundedBorderTextFieldStyle()).padding(6)
            self
        }
    }
    public func interactiveDismissDisabled(_ isDisabled: Bool = true) -> some View { self }
    public func swipeActions<T: View>(edge: HorizontalEdge = .trailing, allowsFullSwipe: Bool = true, @ViewBuilder content: () -> T) -> some View {
        let c = content()
        return contextMenu { c }
    }
    public func bold(_ isActive: Bool = true) -> some View { self }
    public func alert<E: LocalizedError, A: View>(isPresented: Binding<Bool>, error: E?, @ViewBuilder actions: () -> A) -> some View {
        let a = AnyView(actions())
        return Presents(content: AnyView(self), title: Text(error?.errorDescription ?? ""), shown: isPresented, item: error) { _ in (a, AnyView(EmptyView())) }
    }
    public func alert<E: LocalizedError, A: View, M: View>(isPresented: Binding<Bool>, error: E?, @ViewBuilder actions: @escaping (E) -> A,
                                                           @ViewBuilder message: @escaping (E) -> M) -> some View {
        Presents(content: AnyView(self), title: Text(error?.errorDescription ?? ""), shown: isPresented, item: error) { (AnyView(actions($0)), AnyView(message($0))) }
    }
    public func alert<S: StringProtocol, A: View, M: View, T>(_ title: S, isPresented: Binding<Bool>, presenting data: T?,
        @ViewBuilder actions: @escaping (T) -> A, @ViewBuilder message: @escaping (T) -> M) -> some View {
        Presents(content: AnyView(self), title: Text(title), shown: isPresented, item: data) { (AnyView(actions($0)), AnyView(message($0))) }
    }
}
#if targetEnvironment(macCatalyst)
extension Color { public init(cgColor: CGColor) { self.init(UIColor(cgColor: cgColor)) } }
func commandKey() -> Bool { false }
#else
extension Color { public init(cgColor: CGColor) { self.init(NSColor(cgColor: cgColor) ?? .clear) } }
func commandKey() -> Bool { NSEvent.modifierFlags.contains(.command) }
#endif

/// The same fields as InsetListStyle of macOS 11, so that style can draw it
public struct BorderedListStyle: ListStyle {
    let alternates: Bool
    public init() { alternates = false }
    public init(alternatesRowBackgrounds: Bool) { alternates = alternatesRowBackgrounds }
    public static func _makeView<S: Hashable>(value: _GraphValue<_ListValue<Self, S>>, inputs: _ViewInputs) -> _ViewOutputs {
        InsetListStyle._makeView(value: unsafeBitCast(value, to: _GraphValue<_ListValue<InsetListStyle, S>>.self), inputs: inputs)
    }
    public static func _makeViewList<S: Hashable>(value: _GraphValue<_ListValue<Self, S>>, inputs: _ViewListInputs) -> _ViewListOutputs {
        InsetListStyle._makeViewList(value: unsafeBitCast(value, to: _GraphValue<_ListValue<InsetListStyle, S>>.self), inputs: inputs)
    }
}

// MARK: Foundation: dates and languages

extension Date {
    public struct ISO8601FormatStyleOn11: Codable, Hashable {
        public enum DateSeparator: String, Codable { case dash, omitted }
        public enum DateTimeSeparator: String, Codable { case space, standard }
        public enum TimeSeparator: String, Codable { case colon, omitted }
        public enum TimeZoneSeparator: String, Codable { case colon, omitted }
        var options: UInt, zone: TimeZone
        public init(dateSeparator: DateSeparator = .dash, dateTimeSeparator: DateTimeSeparator = .standard, timeSeparator: TimeSeparator = .colon,
                    timeZoneSeparator: TimeZoneSeparator = .omitted, includingFractionalSeconds: Bool = false, timeZone: TimeZone = TimeZone(secondsFromGMT: 0)!) {
            var o: ISO8601DateFormatter.Options = [.withFullDate, .withTime, .withTimeZone]
            if dateSeparator == .dash { o.insert(.withDashSeparatorInDate) }
            if dateTimeSeparator == .space { o.insert(.withSpaceBetweenDateAndTime) }
            if timeSeparator == .colon { o.insert(.withColonSeparatorInTime) }
            if timeZoneSeparator == .colon { o.insert(.withColonSeparatorInTimeZone) }
            if includingFractionalSeconds { o.insert(.withFractionalSeconds) }
            options = o.rawValue
            zone = timeZone
        }
    }
    public func ISO8601Format(_ style: ISO8601FormatStyleOn11 = .init()) -> String {
        let f = ISO8601DateFormatter()
        f.formatOptions = .init(rawValue: style.options)
        f.timeZone = style.zone
        return f.string(from: self)
    }
}
extension Locale {
    public struct LanguageCodeOn11: Hashable, ExpressibleByStringLiteral {
        public let identifier: String
        public init(stringLiteral value: String) { identifier = value }
    }
    public struct RegionOn11: Hashable, ExpressibleByStringLiteral {
        public let identifier: String
        public init(stringLiteral value: String) { identifier = value }
    }
    public struct LanguageOn11: Hashable {
        public var languageCode: LanguageCodeOn11?
    }
    public var language: LanguageOn11 { LanguageOn11(languageCode: languageCode.map { LanguageCodeOn11(stringLiteral: $0) }) }
    public var region: RegionOn11? { regionCode.map { RegionOn11(stringLiteral: $0) } }
}
extension URL {
    public func host(percentEncoded: Bool = true) -> String? { percentEncoded ? URLComponents(url: self, resolvingAgainstBaseURL: true)?.percentEncodedHost : host }
}
