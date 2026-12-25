/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          Preset catalog for the VM Manager wizard.
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#include "qt_presetcatalog.hpp"

#include <QCoreApplication>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>

#include <algorithm>

static QString
tr(const char *text)
{
    return QCoreApplication::translate("PresetCatalog", text);
}

static QStringList
strings(const QJsonValue &v)
{
    QStringList out;
    for (const auto &e : v.toArray())
        out << e.toString();
    return out;
}

bool
PresetCatalog::load(const QByteArray &json, QString *error)
{
    QJsonParseError perr {};
    const auto      doc = QJsonDocument::fromJson(json, &perr);
    if (perr.error != QJsonParseError::NoError || !doc.isObject()) {
        if (error)
            *error = perr.errorString();
        return false;
    }
    const auto root = doc.object();
    if (root.value("version").toInt() < 2) {
        if (error)
            *error = QStringLiteral("unsupported catalog version");
        return false;
    }

    eras_.clear();
    presets_.clear();
    systems_.clear();
    const auto roms = root.value("roms").toObject();
    roms_           = { roms.value("url").toString(), roms.value("sha256").toString(), roms.value("version").toString() };

    for (const auto &e : root.value("eras").toArray()) {
        const auto o = e.toObject();
        eras_.append({ o.value("id").toString(), o.value("range").toString(), o.value("title").toString() });
    }

    for (const auto &e : root.value("systems").toArray()) {
        const auto o = e.toObject();
        PresetOs   s;
        s.id         = o.value("id").toString();
        s.name       = o.value("name").toString();
        s.family     = o.value("family").toString();
        s.media      = o.value("media").toString();
        s.note       = o.value("note").toString();
        s.year       = o.value("year").toInt();
        s.cpuTier    = o.value("cpu").toInt();
        s.maxCpu     = o.value("max_cpu").toInt(-1);
        s.ramKb      = o.value("ram").toInt();
        s.maxRamKb   = o.value("max_ram").toInt(-1);
        s.disks      = o.value("disks").toInt(1);
        s.maxHddMb   = o.value("max_hdd_mb").toInt(0);
        s.boot       = o.value("boot").toString();
        s.requiresOs = o.value("requires_os").toString();
        s.needsScsi  = o.value("needs_scsi").toBool();
        s.serial     = o.value("serial").toBool();
        for (const auto &src : o.value("sources").toArray()) {
            const auto pair = src.toArray();
            s.sources.append({ pair.at(0).toString(), pair.at(1).toString() });
        }
        s.avoidMachines = strings(o.value("avoid_machine"));
        s.avoidCpus     = strings(o.value("avoid_cpu"));
        s.videoOnly     = strings(o.value("video_only"));
        if (s.id.isEmpty()) {
            if (error)
                *error = QStringLiteral("an operating system has no id");
            return false;
        }
        systems_.append(s);
    }

    for (const auto &e : root.value("presets").toArray()) {
        const auto o = e.toObject();
        Preset     p;
        p.id        = o.value("id").toString();
        p.era       = o.value("era").toString();
        p.name      = o.value("name").toString();
        p.blurb     = o.value("blurb").toString();
        p.storage   = o.value("storage").toString();
        p.machine   = o.value("machine").toString();
        p.cpuFamily = o.value("cpu").toArray().at(0).toString();
        p.cpuSpeed  = static_cast<qint64>(o.value("cpu").toArray().at(1).toDouble());
        p.video     = o.value("video").toString();
        p.sound     = o.value("sound").toString();
        p.scsi      = o.value("scsi").toString();
        p.art       = o.value("art").toString();
        p.tier      = o.value("tier").toInt(3);
        p.pop       = o.value("pop").toInt(3);
        p.year      = o.value("year").toInt();
        p.ramKb     = o.value("ram_kb").toInt();
        p.isamemKb  = o.value("isamem_kb").toInt();
        p.cpuTier   = o.value("cpu_tier").toInt();
        p.diskMb    = o.value("disk_mb").toInt(500);
        const auto chs = o.value("disk_chs").toArray();
        if (chs.size() == 3) {
            p.fixedGeometry.cylinders = chs.at(0).toInt();
            p.fixedGeometry.heads     = chs.at(1).toInt();
            p.fixedGeometry.sectors   = chs.at(2).toInt();
        }
        p.cdrom     = o.value("cdrom").toBool();
        for (const auto &f : o.value("fdd").toArray())
            p.fdd << (f.isString() ? f.toString() : QString());
        p.os       = strings(o.value("os"));
        p.tuned    = strings(o.value("tuned"));
        p.untested = strings(o.value("untested"));
        for (const auto &sec : o.value("config").toArray()) {
            const auto          pair = sec.toArray();
            PresetConfigSection section;
            section.first = pair.at(0).toString();
            for (const auto &kv : pair.at(1).toArray())
                section.second.append({ kv.toArray().at(0).toString(), kv.toArray().at(1).toString() });
            p.config.append(section);
        }
        if (p.id.isEmpty() || p.machine.isEmpty() || p.config.isEmpty()) {
            if (error)
                *error = QStringLiteral("preset %1 is incomplete").arg(p.id);
            return false;
        }
        for (const auto &id : p.os) {
            if (!os(id)) {
                if (error)
                    *error = QStringLiteral("preset %1 lists unknown OS %2").arg(p.id, id);
                return false;
            }
        }
        presets_.append(p);
    }
    return true;
}

QList<const Preset *>
PresetCatalog::presets(const QString &era, Order order) const
{
    QList<const Preset *> out;
    for (const auto &p : presets_) {
        if (era.isEmpty() || p.era == era)
            out << &p;
    }
    // Stable, so the catalog's own order breaks ties.
    std::stable_sort(out.begin(), out.end(), [order](const Preset *a, const Preset *b) {
        const auto ka = order == Order::HighEndFirst ? qMakePair(a->tier, a->pop) : qMakePair(a->pop, a->tier);
        const auto kb = order == Order::HighEndFirst ? qMakePair(b->tier, b->pop) : qMakePair(b->pop, b->tier);
        return ka < kb;
    });
    return out;
}

const Preset *
PresetCatalog::preset(const QString &id) const
{
    for (const auto &p : presets_) {
        if (p.id == id)
            return &p;
    }
    return nullptr;
}

const PresetOs *
PresetCatalog::os(const QString &id) const
{
    for (const auto &s : systems_) {
        if (s.id == id)
            return &s;
    }
    return nullptr;
}

static QString
tierName(int tier)
{
    static const char *names[] = { "8088", "286", "386", "486", "Pentium", "Pentium MMX or Pentium Pro", "Pentium II" };
    return (tier >= 0 && tier < 7) ? QString::fromLatin1(names[tier]) : QString::number(tier);
}

static QString
memoryText(int kb)
{
    return kb >= 1024 ? QStringLiteral("%1 MB").arg(kb / 1024) : QStringLiteral("%1 KB").arg(kb);
}

QString
PresetCatalog::blockedReason(const Preset &p, const PresetOs &os)
{
    if (p.cpuTier < os.cpuTier)
        return tr("Needs at least a %1 processor.").arg(tierName(os.cpuTier));
    if (os.maxCpu >= 0 && p.cpuTier > os.maxCpu)
        return tr("Doesn't run on processors newer than a %1.").arg(tierName(os.maxCpu));
    if (p.totalRamKb() < os.ramKb)
        return tr("Needs at least %1 of memory.").arg(memoryText(os.ramKb));
    if (os.maxRamKb >= 0 && p.totalRamKb() > os.maxRamKb)
        return tr("Doesn't work with more than %1 of memory.").arg(memoryText(os.maxRamKb));
    if (os.avoidMachines.contains(p.machine))
        return tr("Known not to work on this motherboard.");
    for (const auto &rule : os.avoidCpus) {
        const auto parts = rule.split(QStringLiteral(">="));
        if (parts.at(0) != p.cpuFamily)
            continue;
        if (parts.size() == 1 || p.cpuSpeed >= parts.at(1).toLongLong() * 1000000)
            return tr("Known not to work with this processor.");
    }
    if (!os.videoOnly.isEmpty() && !os.videoOnly.contains(p.video))
        return tr("Needs a %1 video card.").arg(os.videoOnly.join(QStringLiteral(" or ")));
    if (os.needsScsi && p.scsi.isEmpty())
        return tr("Needs a SCSI controller.");
    return {};
}

bool
PresetCatalog::driveReads(const QString &drive, const QString &media)
{
    if (drive == media)
        return true;
    // 5.25" drives read the lower-density 5.25" formats; 3.5" HD drives read 720 KB disks.
    if (drive == QLatin1String("525_2dd") || drive == QLatin1String("525_2hd") || drive == QLatin1String("525_qd"))
        return media == QLatin1String("525_1dd") || media == QLatin1String("525_2dd");
    if (drive == QLatin1String("35_2hd") || drive == QLatin1String("35_2ed"))
        return media == QLatin1String("35_2dd") || media == QLatin1String("35_2hd");
    return false;
}

QString
PresetCatalog::mediaReason(const Preset &p, const PresetOs &os)
{
    const bool cd = os.media == QLatin1String("cd");
    if (cd && !p.cdrom)
        return tr("Installs from CD-ROM, and this machine has no CD-ROM drive.");
    // A CD install may still boot from a floppy (Windows 95, NT 3.51): any 3.5" HD drive will do.
    const auto floppy = cd ? (os.boot == QLatin1String("floppy") ? QStringLiteral("35_2hd") : QString()) : os.media;
    if (floppy.isEmpty())
        return {};
    for (const auto &d : p.fdd) {
        if (!d.isEmpty() && driveReads(d, floppy))
            return {};
    }
    return tr("Its install disks are %1, which this machine's drives can't read.").arg(floppyName(floppy));
}

QString
PresetCatalog::floppyName(const QString &type)
{
    static const QPair<const char *, const char *> names[] = {
        { "525_1dd", "5.25\" 160/180 KB" }, { "525_2dd", "5.25\" 360 KB" }, { "525_2hd", "5.25\" 1.2 MB" },
        { "525_qd", "5.25\" 720 KB" },      { "35_1dd", "3.5\" 360 KB" },   { "35_2dd", "3.5\" 720 KB" },
        { "35_2hd", "3.5\" 1.44 MB" },      { "35_2ed", "3.5\" 2.88 MB" },
    };
    for (const auto &n : names) {
        if (type == QLatin1String(n.first))
            return QString::fromLatin1(n.second);
    }
    return type;
}

QString
PresetCatalog::storageText(const Preset &p)
{
    // What the new machine gets, from its configuration: the Wizard's disk size and the
    // drives it writes, which can differ from the original PC's (the preset's "storage").
    QString bus;
    for (const auto &section : p.config) {
        for (const auto &kv : section.second) {
            if (kv.first == QLatin1String("hdd_01_parameters"))
                bus = kv.second.section(QStringLiteral(", "), 4, 4).toUpper();
        }
    }
    QStringList parts;
    if (const int mb = p.diskMb; mb > 0) {
        const auto size = mb >= 1000 ? QStringLiteral("%1 GB").arg(QString::number(mb / 1000.0, 'g', 3))
                                     : QStringLiteral("%1 MB").arg(mb);
        parts << (bus.isEmpty() ? tr("%1 hard disk").arg(size) : tr("%1 %2 hard disk").arg(size, bus));
    }
    if (p.cdrom)
        parts << tr("CD-ROM");
    QStringList floppies;
    for (const auto &d : p.fdd) {
        if (!d.isEmpty())
            floppies << floppyName(d);
    }
    if (floppies.size() == 1)
        parts << tr("%1 floppy").arg(floppies.first());
    else if (!floppies.isEmpty())
        parts << tr("%1 floppies").arg(floppies.join(QStringLiteral(" + ")));
    return parts.join(QStringLiteral(", "));
}

PresetGeometry
PresetCatalog::geometryFor(int sizeMb)
{
    // The same translated geometry the image builder uses (lib/machine.py:chs_for).
    PresetGeometry g;
    const qint64   bytes = static_cast<qint64>(sizeMb) * 1024 * 1024;
    g.cylinders          = static_cast<int>(std::clamp<qint64>(bytes / (g.heads * g.sectors * 512), 1, 16383));
    return g;
}

PresetGeometry
PresetCatalog::geometryFor(const Preset &p, int sizeMb)
{
    return p.fixedGeometry.cylinders > 0 ? p.fixedGeometry : geometryFor(sizeMb);
}

int
PresetCatalog::diskMbFor(const Preset &p, const PresetOs *os)
{
    if (p.fixedGeometry.cylinders > 0)
        return p.diskMb; // its one size (the catalog's disk_mb)
    if (os && os->maxHddMb > 0)
        return std::min(p.diskMb, os->maxHddMb);
    return p.diskMb;
}

QString
PresetCatalog::configText(const Preset &p, const QString &diskFile, const Media &media, int diskMb)
{
    const auto geometry = geometryFor(p, diskMb > 0 ? diskMb : p.diskMb);
    QString    out;
    for (const auto &section : p.config) {
        out += QStringLiteral("[%1]\n").arg(section.first);
        const bool drives = section.first == QLatin1String("Floppy and CD-ROM drives");
        for (const auto &kv : section.second) {
            auto value = kv.second;
            if (kv.first == QLatin1String("hdd_01_fn"))
                value = diskFile;
            else if (kv.first == QLatin1String("hdd_01_parameters")) {
                // "spt, hpc, cylinders, 0, bus": keep the bus, use the chosen size.
                auto parts = value.split(QStringLiteral(", "));
                if (parts.size() == 5) {
                    parts[0] = QString::number(geometry.sectors);
                    parts[1] = QString::number(geometry.heads);
                    parts[2] = QString::number(geometry.cylinders);
                    value    = parts.join(QStringLiteral(", "));
                }
            }
            out += QStringLiteral("%1 = %2\n").arg(kv.first, value);
        }
        if (drives) {
            // 86Box mounts an image from fdd_01_fn, never a playlist: the playlist has its own key.
            if (!media.floppy.isEmpty())
                out += QStringLiteral("fdd_01_fn = %1\n").arg(media.floppy);
            if (!media.floppy.isEmpty() && !media.playlist.isEmpty())
                out += QStringLiteral("fdd_01_playlist = %1\nfdd_01_playlist_index = 0\n").arg(media.playlist);
            if (!media.cdrom.isEmpty() && p.cdrom)
                out += QStringLiteral("cdrom_01_image_path = %1\n").arg(media.cdrom);
        }
        out += QStringLiteral("\n");
    }
    return out;
}
