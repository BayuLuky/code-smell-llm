class setFieldValue {
        public void setFieldValue(_Fields field, Object value) {
          switch (field) {
          case SUCCESS:
            if (value == null) {
              unsetSuccess();
            } else {
              setSuccess((List<String>)value);
            }
            break;

          case O1:
            if (value == null) {
              unsetO1();
            } else {
              setO1((MetaException)value);
            }
            break;

          }
        }

}
