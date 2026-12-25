/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          Preset library for the VM Manager wizard.
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#include "qt_presetlibrary.hpp"

#include <QCoreApplication>
#include <QDir>
#include <QDirIterator>
#include <QMap>
#include <QFile>
#include <QFileInfo>
#include <QRegularExpression>
#include <QSaveFile>
#include <QStandardPaths>

#include <algorithm>
#include <cstring>

#include <archive.h>
#include <archive_entry.h>

static QString
tr(const char *text)
{
    return QCoreApplication::translate("PresetLibrary", text);
}

PresetLibrary::PresetLibrary(const QString &root)
    : root_(root.isEmpty() ? defaultRoot() : root)
{
}

static QString &
portableDir()
{
    static QString dir;
    return dir;
}

void
PresetLibrary::setPortableDir(const QString &dir)
{
    portableDir() = dir;
}

QString
PresetLibrary::defaultRoot()
{
    const auto env = qEnvironmentVariable("INFINITEPC_ROOT");
    if (!env.isEmpty())
        return QDir::cleanPath(env);
    if (!portableDir().isEmpty())
        return QDir(portableDir()).filePath(QStringLiteral("library"));
    return QDir(QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation)).filePath(QStringLiteral("86Box/library"));
}

QString
PresetLibrary::masterDir(const QString &preset, const QString &os) const
{
    const QDir dir(QDir(root_).filePath(QStringLiteral("images/hdd/%1/%2").arg(preset, os)));
    if (dir.exists(QStringLiteral("86box.cfg")) && dir.exists(QStringLiteral("disk.img")))
        return dir.path();
    return {};
}

QString
PresetLibrary::mediaDir(const QString &os) const
{
    return QDir(root_).filePath(QStringLiteral("media/%1").arg(os));
}

QString
PresetLibrary::downloadsDir(const QString &os) const
{
    return QDir(root_).filePath(QStringLiteral("downloads/%1").arg(os));
}

bool
PresetLibrary::copySparse(const QString &from, const QString &to, QString *error)
{
    QFile in(from);
    QFile out(to);
    if (!in.open(QIODevice::ReadOnly)) {
        if (error)
            *error = tr("Can't read %1: %2").arg(from, in.errorString());
        return false;
    }
    if (!out.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        if (error)
            *error = tr("Can't write %1: %2").arg(to, out.errorString());
        return false;
    }
    constexpr qint64 block = 64 * 1024;
    QByteArray       buf(block, Qt::Uninitialized);
    const QByteArray zero(block, '\0');
    qint64           pos = 0;
    while (true) {
        const qint64 n = in.read(buf.data(), block);
        if (n < 0) {
            if (error)
                *error = tr("Can't read %1: %2").arg(from, in.errorString());
            return false;
        }
        if (n == 0)
            break;
        // Skip all-zero blocks: seeking past them leaves a hole in the new file.
        if (n != block || memcmp(buf.constData(), zero.constData(), block) != 0) {
            if (!out.seek(pos) || out.write(buf.constData(), n) != n) {
                if (error)
                    *error = tr("Can't write %1: %2").arg(to, out.errorString());
                return false;
            }
        }
        pos += n;
    }
    // A trailing hole still needs the file to have its full length.
    if (!out.resize(pos)) {
        if (error)
            *error = tr("Can't write %1: %2").arg(to, out.errorString());
        return false;
    }
    return true;
}

QString
PresetLibrary::machineConfig(const QString &masterConfig)
{
    // A new machine starts with empty drives and no media history from the master's build,
    // and without the master's uuid: 86Box would stop to ask whether the VM was moved or copied.
    static const QRegularExpression dropped(QStringLiteral(
        "^(uuid|(fdd|cdrom|zip|mo)_\\d+_image_history_\\d+|fdd_\\d+_fn|cdrom_\\d+_image_path|zip_\\d+_fn|mo_\\d+_fn)\\s*="));
    QStringList kept;
    for (const auto &line : masterConfig.split(QLatin1Char('\n'))) {
        if (!dropped.match(line).hasMatch())
            kept << line;
    }
    return kept.join(QLatin1Char('\n'));
}

bool
PresetLibrary::copyMaster(const QString &masterDir, const QString &destDir, QString *error)
{
    const QDir src(masterDir);
    QDir       dst(destDir);
    if (!dst.mkpath(QStringLiteral("."))) {
        if (error)
            *error = tr("Can't create %1").arg(destDir);
        return false;
    }
    if (!copySparse(src.filePath(QStringLiteral("disk.img")), dst.filePath(QStringLiteral("disk.img")), error))
        return false;
    // Masters are kept read-only; the copy is the user's to change.
    QFile::setPermissions(dst.filePath(QStringLiteral("disk.img")),
                          QFileDevice::ReadOwner | QFileDevice::WriteOwner | QFileDevice::ReadGroup | QFileDevice::ReadOther);

    QFile cfg(src.filePath(QStringLiteral("86box.cfg")));
    if (!cfg.open(QIODevice::ReadOnly)) {
        if (error)
            *error = tr("Can't read %1").arg(cfg.fileName());
        return false;
    }
    QSaveFile out(dst.filePath(QStringLiteral("86box.cfg")));
    if (!out.open(QIODevice::WriteOnly) || out.write(machineConfig(QString::fromUtf8(cfg.readAll())).toUtf8()) < 0
        || !out.commit()) {
        if (error)
            *error = tr("Can't write %1").arg(out.fileName());
        return false;
    }

    return copyNvr(src.filePath(QStringLiteral("nvr")), destDir, error);
}

bool
PresetLibrary::copyNvr(const QString &fromDir, const QString &destDir, QString *error)
{
    const QDir nvr(fromDir);
    if (!nvr.exists())
        return true;
    QDir dst(destDir);
    dst.mkpath(QStringLiteral("nvr"));
    for (const auto &f : nvr.entryList(QDir::Files)) {
        const auto to = dst.filePath(QStringLiteral("nvr/") + f);
        QFile::remove(to);
        if (!QFile::copy(nvr.filePath(f), to)) {
            if (error)
                *error = tr("Can't copy %1").arg(nvr.filePath(f));
            return false;
        }
        // Masters and resources are read-only; 86Box rewrites the CMOS and flash on exit.
        QFile::setPermissions(to, QFileDevice::ReadOwner | QFileDevice::WriteOwner | QFileDevice::ReadGroup | QFileDevice::ReadOther);
    }
    return true;
}

QString
PresetLibrary::presetCmosDir(const QString &preset, int diskMb)
{
    return QStringLiteral(":/presets/nvr/%1/%2").arg(preset).arg(diskMb);
}

static const QStringList &
floppyExtensions()
{
    static const QStringList ext = { "img", "ima", "vfd", "flp", "dsk", "86f", "imd", "td0", "fdi", "mfm", "xdf", "dmf" };
    return ext;
}

bool
PresetLibrary::isFloppyImage(const QString &path)
{
    return floppyExtensions().contains(QFileInfo(path).suffix().toLower());
}

bool
PresetLibrary::isCdImage(const QString &path)
{
    static const QStringList ext = { "iso", "cue", "mds", "mdx", "chd", "nrg" };
    return ext.contains(QFileInfo(path).suffix().toLower());
}

bool
PresetLibrary::isArchive(const QString &path)
{
    static const QStringList ext = { "7z", "zip", "rar", "tar", "gz", "tgz", "xz", "bz2" };
    return ext.contains(QFileInfo(path).suffix().toLower());
}

// Natural order, so "Disk 2" comes before "Disk 10". QCollator's numeric mode isn't used: it
// depends on the platform and the locale (ignored under C.UTF-8 on Linux).
static bool
naturalLess(const QString &a, const QString &b)
{
    qsizetype i = 0;
    qsizetype j = 0;
    while (i < a.size() && j < b.size()) {
        if (a[i].isDigit() && b[j].isDigit()) {
            const auto ni = i;
            const auto nj = j;
            while (i < a.size() && a[i].isDigit())
                i++;
            while (j < b.size() && b[j].isDigit())
                j++;
            // Compare the numbers by value: without leading zeros, longer is larger.
            auto x = QStringView(a).mid(ni, i - ni);
            auto y = QStringView(b).mid(nj, j - nj);
            while (x.size() > 1 && x.front() == u'0')
                x = x.mid(1);
            while (y.size() > 1 && y.front() == u'0')
                y = y.mid(1);
            if (x.size() != y.size())
                return x.size() < y.size();
            if (const int c = x.compare(y); c != 0)
                return c < 0;
            continue;
        }
        const auto ca = a[i].toCaseFolded();
        const auto cb = b[j].toCaseFolded();
        if (ca != cb)
            return ca < cb;
        i++;
        j++;
    }
    if ((a.size() - i) != (b.size() - j))
        return (a.size() - i) < (b.size() - j);
    return a < b;
}

PresetLibrary::Found
PresetLibrary::findMediaIn(const QString &dir)
{
    Found         found;
    QDirIterator  it(dir, QDir::Files, QDirIterator::Subdirectories);
    while (it.hasNext()) {
        const auto path = it.next();
        if (isFloppyImage(path))
            found.floppies << path;
        else if (isCdImage(path))
            found.cds << path;
    }
    std::sort(found.floppies.begin(), found.floppies.end(), naturalLess);
    std::sort(found.cds.begin(), found.cds.end(), naturalLess);
    return found;
}

static qint64
driveBytes(const QString &type)
{
    // The largest image each drive type takes; 3.5" HD allows DMF (1.68 MB) disks.
    static const QPair<const char *, qint64> sizes[] = {
        { "525_1dd", 184320 }, { "525_2dd", 368640 },  { "525_qd", 737280 },  { "525_2hd", 1228800 },
        { "35_1dd", 368640 },  { "35_2dd", 737280 },   { "35_2hd", 1802240 }, { "35_2ed", 2949120 },
    };
    for (const auto &s : sizes) {
        if (type == QLatin1String(s.first))
            return s.second;
    }
    return 0; // unknown: any
}

QStringList
PresetLibrary::installSet(const QStringList &floppies, const QString &driveType)
{
    // One set per folder.
    QMap<QString, QStringList> sets;
    QMap<QString, qint64>      largest;
    for (const auto &f : floppies) {
        const QFileInfo fi(f);
        sets[fi.absolutePath()] << f;
        largest[fi.absolutePath()] = qMax(largest.value(fi.absolutePath()), fi.size());
    }
    QStringList chosen = floppies;
    if (sets.size() > 1) {
        const qint64 cap  = driveBytes(driveType);
        QString      best;
        for (auto it = largest.constBegin(); it != largest.constEnd(); ++it) {
            const bool fits = cap == 0 || it.value() <= cap;
            if (fits && (best.isEmpty() || it.value() > largest.value(best)))
                best = it.key();
        }
        if (!best.isEmpty())
            chosen = sets.value(best);
    }
    // floppies is in disk order already: a stable sort keeps it among the rest.
    static const QRegularExpression boot(QStringLiteral("install|boot"), QRegularExpression::CaseInsensitiveOption);
    std::stable_sort(chosen.begin(), chosen.end(), [](const QString &a, const QString &b) {
        return boot.match(QFileInfo(a).completeBaseName()).hasMatch() && !boot.match(QFileInfo(b).completeBaseName()).hasMatch();
    });
    return chosen;
}

PresetLibrary::Found
PresetLibrary::findMedia(const QString &os) const
{
    return findMediaIn(mediaDir(os));
}

int
PresetLibrary::importArchive(const QString &archivePath, const QString &destDir, QString *error)
{
    struct archive *a = archive_read_new();
    archive_read_support_filter_all(a);
    archive_read_support_format_all(a);
    if (archive_read_open_filename(a, QFile::encodeName(archivePath).constData(), 64 * 1024) != ARCHIVE_OK) {
        if (error)
            *error = tr("Can't open %1: %2").arg(archivePath, QString::fromUtf8(archive_error_string(a)));
        archive_read_free(a);
        return -1;
    }
    QDir dst(destDir);
    dst.mkpath(QStringLiteral("."));
    int                   count = 0;
    struct archive_entry *entry;
    int                   r;
    while ((r = archive_read_next_header(a, &entry)) == ARCHIVE_OK) {
        if (archive_entry_filetype(entry) != AE_IFREG)
            continue;
        const auto inner = QString::fromUtf8(archive_entry_pathname_utf8(entry) ? archive_entry_pathname_utf8(entry)
                                                                                  : archive_entry_pathname(entry));
        if (!isFloppyImage(inner) && !isCdImage(inner))
            continue;
        // Keep only the file name: archive paths are not trusted to stay inside destDir.
        const auto name = QFileInfo(inner).fileName();
        if (name.isEmpty() || name.startsWith(QLatin1Char('.')))
            continue;
        QFile out(dst.filePath(name));
        if (!out.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            if (error)
                *error = tr("Can't write %1").arg(out.fileName());
            archive_read_free(a);
            return -1;
        }
        const void *buf;
        size_t      size;
        la_int64_t  offset;
        while ((r = archive_read_data_block(a, &buf, &size, &offset)) == ARCHIVE_OK) {
            if (!out.seek(offset) || out.write(static_cast<const char *>(buf), static_cast<qint64>(size)) != static_cast<qint64>(size)) {
                if (error)
                    *error = tr("Can't write %1").arg(out.fileName());
                archive_read_free(a);
                return -1;
            }
        }
        if (r != ARCHIVE_EOF) {
            if (error)
                *error = tr("Can't extract %1: %2").arg(inner, QString::fromUtf8(archive_error_string(a)));
            archive_read_free(a);
            return -1;
        }
        out.close();
        count++;
    }
    if (r != ARCHIVE_EOF) {
        if (error)
            *error = tr("Can't read %1: %2").arg(archivePath, QString::fromUtf8(archive_error_string(a)));
        archive_read_free(a);
        return -1;
    }
    archive_read_free(a);
    return count;
}

QString
PresetLibrary::writePlaylist(const QStringList &floppies, const QString &path)
{
    const QDir base = QFileInfo(path).absoluteDir();
    QSaveFile  f(path);
    if (!f.open(QIODevice::WriteOnly | QIODevice::Text))
        return {};
    for (const auto &fl : floppies)
        f.write((base.relativeFilePath(fl) + QLatin1Char('\n')).toUtf8());
    return f.commit() ? path : QString();
}
