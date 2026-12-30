# source : mnt IMG DIR [ro] / unmnt DIR   (sans partitions de loop : on passe par les décalages)
off() { sfdisk -J "$1" | jq ".partitiontable.partitions[$2].start*512"; }
siz() { sfdisk -J "$1" | jq ".partitiontable.partitions[$2].size*512"; }
mnt() { mkdir -p "$2"; mount -o "loop,offset=$(off "$1" 1),sizelimit=$(siz "$1" 1)${3:+,$3}" "$1" "$2" && mount -o "loop,offset=$(off "$1" 0),sizelimit=$(siz "$1" 0)${3:+,$3}" "$1" "$2/boot/firmware"; }
unmnt() { umount "$1/boot/firmware"; umount "$1"; }
