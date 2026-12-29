"""Make BFD's symbol table traversal match the Debian LP64 build on MinGW."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "bfd"
for name in ("bfd-in.h", "bfd-in2.h"):
    path = root / name
    old = path.read_text()
    new = old.replace("  unsigned long hash;", "  uint64_t hash;")
    new = new.replace("const char *, unsigned long);", "const char *, uint64_t);", 1)
    if "uint64_t hash;" not in new:
        raise ValueError(f"unexpected BFD declaration in {path}")
    if new != old:
        path.write_text(new)
path = root / "hash.c"
old = path.read_text()
new = old.replace("static inline unsigned long\nbfd_hash_hash", "static inline uint64_t\nbfd_hash_hash")
new = new.replace("unsigned long hash;", "uint64_t hash;").replace("unsigned long hash)", "uint64_t hash)")
if "uint64_t\nbfd_hash_hash" not in new:
    raise ValueError("unexpected BFD symbol hash")
if new != old:
    path.write_text(new)

path = root / "elf32-arm.c"
old = path.read_text()
anchor = """      /* Place the cortex a8 stubs last.  */
      htab->fix_cortex_a8 = -1;
      bfd_hash_traverse (table, arm_build_one_stub, info);"""
replacement = """      /* BFD section IDs vary by host. For a pinned release the caller may
         supply the Debian link's source-section order for these veneers.  */
      const char *order = getenv ("ACM_ARM_A8_ORDER");
      htab->fix_cortex_a8 = -1;
      if (order == NULL)
        bfd_hash_traverse (table, arm_build_one_stub, info);
      else
        {
          FILE *file = fopen (order, "r");
          unsigned int count = htab->num_a8_erratum_fixes;
          struct elf32_arm_stub_hash_entry **entries =
            (struct elf32_arm_stub_hash_entry **) bfd_zmalloc (count * sizeof (*entries));
          unsigned int row, i, previous;
          char section_name[4096];
          unsigned long offset;
          bool ok = file != NULL && (count == 0 || entries != NULL);
          for (row = 0; ok && row < count; ++row)
            {
              ok = fscanf (file, "%4095s %lx", section_name, &offset) == 2;
              if (!ok)
                break;
              for (i = 0; i < count; ++i)
                {
                  struct a8_erratum_fix *fix = &htab->a8_erratum_fixes[i];
                  if (offset == fix->offset
                      && strcmp (section_name, fix->section->name) == 0)
                    {
                      entries[row] = arm_stub_hash_lookup (table, fix->stub_name,
                                                          false, false);
                      break;
                    }
                }
              ok = i < count && entries[row] != NULL;
              for (previous = 0; ok && previous < row; ++previous)
                ok = entries[previous] != entries[row];
            }
          if (ok)
            ok = fscanf (file, "%4095s", section_name) == EOF && !ferror (file);
          if (file != NULL)
            fclose (file);
          for (row = 0; ok && row < count; ++row)
            ok = arm_build_one_stub (&entries[row]->root, info);
          free (entries);
          if (!ok)
            {
              _bfd_error_handler (_("pinned Cortex-A8 veneer order does not match the link"));
              return false;
            }
        }"""
if "ACM_ARM_A8_ORDER" not in old:
    if old.count(anchor) != 1:
        raise ValueError("unexpected ARM veneer emission loop")
    path.write_text(old.replace(anchor, replacement))
