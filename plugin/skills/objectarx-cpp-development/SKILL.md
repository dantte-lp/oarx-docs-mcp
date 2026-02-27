---
name: objectarx-cpp-development
description: Use when writing or reviewing C++ ObjectARX code. Triggers on AcDb, AcGe, AcEd, AcRx class prefixes, Acad::ErrorStatus, acdbOpenObject, ObjectARX includes like dbmain.h or dbents.h, or .arx module development.
---

# ObjectARX C++ Development

Guide for writing correct C++ ObjectARX code using the oarx-docs MCP server.

## Critical Rule

**ALWAYS call `lookup_class` before using any ObjectARX C++ class or function.** Never guess method signatures, parameter types, or return values. The ObjectARX API has 40,000+ documented items — look them up.

## Before Writing Code

1. Look up every ObjectARX class you plan to use:
   ```
   lookup_class("AcDbLine", guide="arxref")
   ```
2. Check the developer guide for the pattern you need:
   ```
   search_docs("creating custom entities", guide="arxdev")
   ```
3. If unsure about class hierarchy, look up the base class first:
   ```
   lookup_class("AcDbEntity", guide="arxref")
   lookup_class("AcDbObject", guide="arxref")
   ```

## Required Patterns

### Open/Close Protocol

Every database object must be opened before access and closed after:

```cpp
// PREFERRED: Smart pointer (RAII) — AcDbObjectPointer or AcDbSmartObjectPointer
AcDbObjectPointer<AcDbLine> pLine(lineId, AcDb::kForRead);
if (pLine.openStatus() != Acad::eOk) { /* handle error */ }
// pLine auto-closes on scope exit
// AcDbSmartObjectPointer<T> is similar but uses reference counting

// ALTERNATIVE: Manual open/close
AcDbLine* pLine = nullptr;
Acad::ErrorStatus es = acdbOpenObject(pLine, lineId, AcDb::kForRead);
if (es != Acad::eOk) { /* handle error */ }
// ... use pLine ...
pLine->close();
```

### Error Status Checking

Always check `Acad::ErrorStatus`:

```cpp
Acad::ErrorStatus es = pEntity->transformBy(xform);
if (es != Acad::eOk) {
    acutPrintf(_T("\nError: %s"), acadErrorStatusText(es));
    return es;
}
```

### Object ID — Never Raw Pointers Across Boundaries

```cpp
// WRONG: storing raw pointer
AcDbLine* pLine = ...; // pointer invalid after close!

// RIGHT: store ObjectId, reopen when needed
AcDbObjectId lineId = pLine->objectId();
pLine->close();
// later...
AcDbObjectPointer<AcDbLine> pLine2(lineId, AcDb::kForWrite);
```

### Adding Entities to Model Space

```cpp
AcDbBlockTable* pBlockTable;
acdbHostApplicationServices()->workingDatabase()
    ->getBlockTable(pBlockTable, AcDb::kForRead);

AcDbBlockTableRecord* pModelSpace;
pBlockTable->getAt(ACDB_MODEL_SPACE, pModelSpace, AcDb::kForWrite);
pBlockTable->close();

AcDbObjectId newId;
pModelSpace->appendAcDbEntity(newId, pNewEntity);
pNewEntity->close();
pModelSpace->close();
```

### Custom Entity Overrides

When creating custom entities, look up which virtuals to override:
```
search_docs("custom entity virtual methods", guide="arxdev")
lookup_class("AcDbEntity", guide="arxref")
```

Key overrides: `worldDraw`, `viewportDraw`, `transformBy`, `getGripPoints`, `moveGripPointsAt`, `dwgInFields`, `dwgOutFields`, `dxfInFields`, `dxfOutFields`.

## Common Mistakes

- **Not closing objects** — always use `AcDbObjectPointer<T>` or explicit `close()`
- **Guessing parameter types** — look up the exact signature with `lookup_class`
- **Ignoring ErrorStatus** — every ObjectARX call returns a status; check it
- **Storing raw pointers** — use `AcDbObjectId` for persistence
- **Wrong open mode** — use `kForRead` unless modifying, upgrade with `upgradeOpen()`
