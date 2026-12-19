class eGet {
      @Override
      public Object eGet(int featureID, boolean resolve, boolean coreType)
      {
        switch (featureID)
        {
          case ImportUriUiPackage.IMPORT__IMPORT_URI:
            return getImportURI();
        }
        return super.eGet(featureID, resolve, coreType);
      }

}
