/* Bound on the run table a payload may carry. gold's 2.35 GiB system image came out as
 * 712 runs; 4096 leaves room for a more fragmented image without inviting a bad table. */
#define UFS_RUNS_MAX 4096u
