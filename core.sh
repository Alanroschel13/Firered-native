set -e
C=${CMAKE:-cmake}
opts="-DLIBMGBA_ONLY=ON -DBUILD_LIBRETRO=ON -DM_CORE_GB=OFF -DCMAKE_BUILD_TYPE=Release"
$C -S /tmp/mgba -B /tmp/$1 $opts "${@:2}"
$C --build /tmp/$1 --target mgba_libretro -j6
