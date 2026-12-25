/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          Preset catalog for the VM Manager wizard: curated machines,
 *          the operating systems each can run, and the 86Box
 *          configuration that builds them. Qt Core only, so it can be
 *          tested without a display or the emulator.
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#ifndef QT_PRESETCATALOG_HPP
#define QT_PRESETCATALOG_HPP

#include <QByteArray>
#include <QList>
#include <QPair>
#include <QString>
#include <QStringList>

struct PresetEra {
    QString id;
    QString range; // "1981-1986"
    QString title;
};

struct PresetSource {
    QString kind; // "winworld", "microsoft", "official", "byo" (bring your own)
    QString url;
};

struct PresetOs {
    QString             id;
    QString             name;
    QString             family;
    QString             media; // install media: a floppy type ("35_2hd") or "cd"
    QString             note;
    int                 year     = 0;
    int                 cpuTier  = 0; // 0 8088, 1 286, 2 386, 3 486, 4 Pentium, 5 PMMX/PPro, 6 PII+
    int                 maxCpu   = -1;
    int                 ramKb    = 0;
    int                 maxRamKb = -1;
    int                 disks    = 1;
    int                 maxHddMb = 0;  // largest disk it can use, 0 for no limit
    QString             boot;          // "floppy" or "cd" when that differs from the media
    QString             requiresOs;    // e.g. "dos" for Windows 1.x to 3.x
    bool                needsScsi = false;
    bool                serial    = false; // asks for a product key
    QList<PresetSource> sources;
    QStringList         avoidMachines;
    QStringList         avoidCpus;  // "family" or "family>=MHz"
    QStringList         videoOnly;  // video cards it supports, if limited
};

struct PresetGeometry {
    int cylinders = 0;
    int heads     = 16;
    int sectors   = 63;
};

using PresetConfigSection = QPair<QString, QList<QPair<QString, QString>>>;

struct Preset {
    QString     id;
    QString     era;
    QString     name;
    QString     blurb;
    QString     storage;
    QString     machine;
    QString     cpuFamily;
    qint64      cpuSpeed = 0;
    QString     video;
    QString     sound;
    QString     scsi;
    QString     art; // resource path relative to the catalog, "art/<id>.jpg"
    int         tier     = 3; // 1 is the high end of its era, 5 the budget end
    int         pop      = 3; // 1 is iconic, 5 obscure
    int         year     = 0;
    int         ramKb    = 0;
    int         isamemKb = 0;
    int         cpuTier  = 0;
    int         diskMb   = 0;
    // The one geometry its disk controller or BIOS takes (an IBM XTA interface, the Toshiba
    // T3100e's drive table), whatever the size; cylinders 0 when any will do.
    PresetGeometry fixedGeometry;
    bool        cdrom    = false;
    QStringList fdd; // drive types for A: and B:, "" for none
    QStringList os;  // operating systems offered, best first
    QStringList tuned;
    QStringList untested;
    QList<PresetConfigSection> config; // the 86box.cfg, with "@DISK@" for the hard disk file

    int totalRamKb() const { return ramKb + isamemKb; }
};

// The ROM set the catalog was built against: an archive of github.com/86Box/roms.
struct PresetRoms {
    QString url;
    QString sha256;
    QString version;
};

class PresetCatalog {
public:
    enum class Order {
        HighEndFirst, // tier, then popularity
        PopularFirst  // popularity, then tier
    };

    bool load(const QByteArray &json, QString *error = nullptr);

    const QList<PresetEra> &eras() const { return eras_; }
    QList<const Preset *>   presets(const QString &era, Order order) const; // era "" is all
    const Preset           *preset(const QString &id) const;
    const PresetOs         *os(const QString &id) const;
    const QList<PresetOs>  &systems() const { return systems_; }
    const PresetRoms       &roms() const { return roms_; }

    // Why an OS can't run on a preset at all ("" if it can): CPU, memory, known-bad machines.
    static QString blockedReason(const Preset &preset, const PresetOs &os);
    // Why the OS can't be installed from its own media on the preset ("" if it can): the drives
    // can't read the install floppies, or there's no CD-ROM drive. A pre-installed image can
    // still be used.
    static QString mediaReason(const Preset &preset, const PresetOs &os);
    static bool    driveReads(const QString &drive, const QString &media);
    static QString floppyName(const QString &type); // "35_2hd" -> 3.5" 1.44 MB
    // The new machine's drives, from its configuration ("4 GB IDE hard disk, CD-ROM, ...").
    static QString storageText(const Preset &preset);

    static PresetGeometry geometryFor(int sizeMb);
    // The preset's fixed geometry if it has one, else geometryFor(sizeMb).
    static PresetGeometry geometryFor(const Preset &preset, int sizeMb);

    struct Media {
        QString floppy;   // image for A:
        QString playlist; // .m3u of the whole set, which floppy starts, for stepping through it
        QString cdrom;  // image for the first CD-ROM drive
    };
    // Disk size for a fresh install: the preset's, capped at what the OS can use.
    static int diskMbFor(const Preset &preset, const PresetOs *os);
    // The 86box.cfg text for a new machine with a blank disk of diskMb (0: the preset's size).
    static QString configText(const Preset &preset, const QString &diskFile, const Media &media, int diskMb = 0);

private:
    QList<PresetEra> eras_;
    QList<Preset>    presets_;
    QList<PresetOs>  systems_;
    PresetRoms       roms_;
};

#endif
