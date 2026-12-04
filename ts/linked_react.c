#ifdef VU_LINK_REACT
extern char *vu_react_lint(const void *, size_t, const void *, size_t, const void *, size_t, bool);
extern void vu_react_free(char *);
#endif

bool vl_react_linked(void) {
#ifdef VU_LINK_REACT
  return true;
#else
  return false;
#endif
}

vu_str vl_react_diagnostics(const vu_str *src, const vu_str *path, const vu_str *config, bool js_rules) {
#ifdef VU_LINK_REACT
  if (!src->len) return vu_str_from("[]", 2);
  char *data = vu_react_lint(src->data, src->len, path->data, path->len, config->data, config->len, js_rules);
  vu_str result = vu_str_from(data, strlen(data));
  vu_react_free(data);
  return result;
#else
  return vu_str_from("", 0);
#endif
}
