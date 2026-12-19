class emitCompareBranch {
        public void emitCompareBranch(PlatformKind cmpKind, Value x, Value y, Condition cond, boolean unorderedIsTrue, LabelRef trueDestination, LabelRef falseDestination,
                        double trueDestinationProbability) {
            Value localX = x;
            Value localY = y;
            if (localX instanceof HotSpotObjectConstant) {
                localX = load(localX);
            }
            if (localY instanceof HotSpotObjectConstant) {
                localY = load(localY);
            }
            super.emitCompareBranch(cmpKind, localX, localY, cond, unorderedIsTrue, trueDestination, falseDestination, trueDestinationProbability);
        }

}
